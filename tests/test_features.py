"""Test hồ sơ, mức tham khảo, nhật ký, chuỗi ngày, tủ lạnh, so sánh, trợ lý AI."""
import io
import json
import sys
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

from PIL import Image
from streamlit.testing.v1 import AppTest

import ai_client
import config
import inventory
import nutrition
import storage
import targets
import tracker
from test_ai_client import FakeClient
from views import compare_view

config.USER_DATA_DIR = Path(tempfile.mkdtemp(prefix="nutrilens_test_"))

DAY = date(2026, 12, 12)  # thứ Bảy
ADULT = {"sex": "Nam", "age": 20, "height_cm": 170, "weight_kg": 65.0, "activity": "moderate",
         "goal": "maintain", "diet": "balanced", "meals_per_day": 3, "target_weight": None, "weeks": 12,
         "allergies": [], "conditions": []}


def profile(**changes):
    return {**ADULT, **changes}


def entry(day, meal="Sáng", time="07:00", **values):
    return tracker.make_entry("món", 100, meal, day, time, {"kcal": 100, "protein": 10, **values})


class TargetTest(unittest.TestCase):
    def test_mifflin_st_jeor_by_hand(self):
        result = targets.compute(profile())
        # 10×65 + 6,25×170 − 5×20 + 5 = 1617,5; × 1,55
        self.assertAlmostEqual(result["bmr"], 1617.5)
        self.assertAlmostEqual(result["kcal"], 1617.5 * 1.55)
        macros = result["protein"] * 4 + result["carb"] * 4 + result["fat"] * 9
        self.assertAlmostEqual(macros, result["kcal"])
        female = targets.compute(profile(sex="Nữ"))
        self.assertAlmostEqual(female["bmr"], 1617.5 - 166)
        self.assertEqual((female["water"], result["water"]), (1600, 2000))

    def test_fast_weight_loss_is_capped(self):
        result = targets.compute(profile(goal="lose_fat", weight_kg=80.0, target_weight=60.0, weeks=4))
        self.assertAlmostEqual(result["tdee"] - result["kcal"], targets.MAX_DEFICIT)
        self.assertIn("quá nhanh", " ".join(result["notes"]))

    def test_never_below_floor(self):
        result = targets.compute(profile(sex="Nữ", weight_kg=50.0, height_cm=155, activity="sedentary",
                                         goal="lose_fat", target_weight=47.0))
        self.assertGreaterEqual(result["kcal"], min(1200, result["tdee"]))

    def test_no_diet_for_minor_underweight_or_sick(self):
        for case in (profile(age=16, goal="lose_fat"), profile(weight_kg=48.0, goal="lose_fat"),
                     profile(conditions=["diabetes"], goal="lose_fat"),
                     profile(conditions=["pregnant"], goal="recomp", sex="Nữ")):
            result = targets.compute(case)
            self.assertEqual(result["goal"], "maintain", case)
            self.assertAlmostEqual(result["kcal"], result["tdee"])
            self.assertTrue(result["notes"])

    def test_kidney_keeps_protein_low(self):
        result = targets.compute(profile(conditions=["kidney"], diet="high_protein"))
        self.assertAlmostEqual(result["protein"], 0.8 * 65)

    def test_coach_advice_when_user_does_not_know(self):
        self.assertEqual(targets.recommend(profile(weight_kg=50.0))["goal"], "gain_weight")   # BMI 17,3
        self.assertEqual(targets.recommend(profile(weight_kg=80.0))["goal"], "lose_fat")      # BMI 27,7
        self.assertEqual(targets.recommend(profile(weight_kg=60.0))["goal"], "gain_muscle")
        result = targets.compute(profile(weight_kg=80.0, goal="auto", diet="auto"))
        self.assertEqual((result["goal"], result["diet"]), ("lose_fat", "balanced"))


class TrackerTest(unittest.TestCase):
    def test_totals_and_difference(self):
        table = nutrition.load_table()
        values = nutrition.portion("trứng", 100, table)
        self.assertEqual(values["kcal"], 143)
        self.assertAlmostEqual(values["protein"], 12.6)
        rows = {r["key"]: r for r in tracker.compare(
            tracker.totals([entry(DAY, sodium=2500)]), targets.compute(profile()))}
        self.assertIn("Thiếu", rows["protein"]["note"])
        self.assertIn("Vượt 500", rows["sodium"]["note"])

    def test_missing_value_is_reported_not_guessed(self):
        table = nutrition.load_table()
        totals, missing = nutrition.total_portions([("chả lụa", 100), ("trứng", 100)], table)
        self.assertEqual((totals["kcal"], missing), (143, ["chả lụa"]))

    def test_daily_streak(self):
        diary = [entry(DAY - timedelta(days=n)) for n in (1, 2, 3, 6, 7, 8, 9)]
        self.assertEqual(tracker.daily_streak(diary, DAY), (3, 4))   # hôm nay chưa ghi vẫn còn chuỗi
        self.assertEqual(tracker.daily_streak(diary + [entry(DAY)], DAY), (4, 4))
        self.assertEqual(tracker.daily_streak(diary, DAY + timedelta(days=1)), (0, 4))

    def test_weekly_streak(self):
        monday = DAY - timedelta(days=DAY.weekday())
        diary = [entry(monday - timedelta(weeks=week) + timedelta(days=d))
                 for week in (1, 2) for d in range(5)]
        self.assertEqual(tracker.weekly_streak(diary, DAY), (2, 2, 0))
        diary += [entry(monday + timedelta(days=d)) for d in range(5)]
        self.assertEqual(tracker.weekly_streak(diary, DAY), (3, 3, 5))

    def test_periods_and_report(self):
        self.assertEqual(tracker.period_range("Tuần", DAY), (date(2026, 12, 7), date(2026, 12, 13)))
        self.assertEqual(tracker.period_range("Tháng", DAY), (date(2026, 12, 1), date(2026, 12, 31)))
        diary = [entry(DAY, time="22:00", meal="Tối"), entry(DAY - timedelta(days=1))]
        summary = tracker.summarize(diary, {DAY.isoformat(): 1000}, *tracker.period_range("Tuần", DAY))
        self.assertEqual((summary["logged_days"], summary["late_meals"]), (2, 1))
        self.assertAlmostEqual(summary["average"]["kcal"], 100)
        self.assertIn("2/7 ngày", tracker.remarks(summary, targets.compute(profile()))[0])


class InventoryTest(unittest.TestCase):
    def setUp(self):
        self.table = nutrition.load_table()

    def test_merge_and_expiry(self):
        fridge = inventory.add_items([], [inventory.new_item("trứng", 100, DAY + timedelta(days=2))], self.table)
        fridge = inventory.add_items(fridge, [
            inventory.new_item("hột gà", 50, DAY + timedelta(days=2)),
            inventory.new_item("sữa tươi", 500, DAY - timedelta(days=1)),
            inventory.new_item("gạo", 1000),
        ], self.table)
        self.assertEqual([i["grams"] for i in fridge], [150, 500, 1000])
        self.assertEqual([i["name"] for i in inventory.expiring(fridge, DAY)], ["trứng"])
        self.assertEqual([i["name"] for i in inventory.expired(fridge, DAY)], ["sữa tươi"])
        self.assertEqual(inventory.entries_for_ai(fridge, DAY), ["trứng 150 g (sắp hết hạn)", "gạo 1000 g"])

    def test_deduct_after_cooking(self):
        fridge = [inventory.new_item("trứng gà", 60, DAY + timedelta(days=9)),
                  inventory.new_item("trứng gà", 100, DAY + timedelta(days=1)),
                  inventory.new_item("gạo trắng", 500)]
        plan = inventory.plan_deduction(fridge, [("trứng", 130), ("cơm", 100), ("tôm", 50)], DAY, self.table)
        taken = {(row["name"], row["have"]): row["deduct"] for row in plan}
        self.assertEqual(taken[("trứng gà", 100)], 100)           # lô gần hết hạn bị trừ trước
        self.assertEqual(taken[("trứng gà", 60)], 30)
        self.assertAlmostEqual(taken[("gạo trắng", 500)], 100 * 130 / 365, delta=0.1)  # cơm -> gạo
        left = inventory.apply_deduction(fridge, plan)
        self.assertEqual([(i["name"], i["grams"]) for i in left], [("trứng gà", 30), ("gạo trắng", 464.4)])


class StorageTest(unittest.TestCase):
    def test_save_load_and_bad_codes(self):
        code = storage.new_code()
        data = storage.empty()
        data["profile"] = profile()
        storage.save(code, data)
        self.assertEqual(storage.load(code), data)
        for bad in ("../../etc/passwd", "abc", "", None):
            self.assertFalse(storage.valid_code(bad))
        self.assertIsNone(storage.load("../../etc/passwd"))
        with self.assertRaises(ValueError):
            storage.parse('{"version": 1, "diary": {}}')
        with self.assertRaises(ValueError):
            storage.parse("[1, 2]")


class CompareTest(unittest.TestCase):
    def test_sugar_and_salt(self):
        table = nutrition.load_table()
        items = [compare_view.food_item(name, 100, table) for name in ("sữa tươi", "sữa đặc", "nước mắm")]
        self.assertAlmostEqual(items[2]["values"]["salt"], 7850 * 2.5 / 1000)
        lines = " ".join(compare_view.verdicts(items[:2]))
        self.assertIn("Ít đường nhất: **sữa tươi**", lines)

    def test_label_without_value_is_not_zero(self):
        item = compare_view.label_item({
            "name": "Bánh", "kcal": 500, "protein_g": -1, "fat_g": 20, "carb_g": 60, "fiber_g": -1,
            "sugar_g": 30, "sodium_mg": -1, "ingredients": ["bột mì", "đường"]})
        self.assertIsNone(item["values"]["protein"])
        self.assertIsNone(item["values"]["salt"])


def start(code=None, **state):
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=30)
    app.secrets["GEMINI_API_KEY"] = state.pop("key", "")
    if code:
        app.query_params["ho_so"] = code
    for name, value in state.items():
        app.session_state[name] = value
    return app.run()


def saved_user(**changes):
    code = storage.new_code()
    data = {**storage.empty(), "profile": profile(), **changes}
    storage.save(code, data)
    return code


class AppFlowTest(unittest.TestCase):
    def test_new_user_answers_questions_then_returns(self):
        app = start()
        self.assertFalse(app.exception)
        self.assertEqual(len(app.tabs), 0)  # chưa có hồ sơ thì hỏi trước
        app.radio(key="new_sex").set_value("Nữ")
        app.number_input(key="new_age").set_value(19)
        app.number_input(key="new_height_cm").set_value(160)
        app.number_input(key="new_weight_kg").set_value(52.0)
        app.selectbox(key="new_activity").set_value("light")
        app.button[[b.label for b in app.button].index("Lưu hồ sơ và xem mức tham khảo")].click().run()
        self.assertFalse(app.exception)
        self.assertEqual(len(app.tabs), 7)
        code = app.session_state["code"]
        self.assertEqual(storage.load(code)["profile"]["weight_kg"], 52.0)

        again = start(code)  # mở lại đúng địa chỉ: không hỏi nữa
        self.assertFalse(again.exception)
        self.assertEqual(len(again.tabs), 7)

    def test_incomplete_form_is_rejected(self):
        app = start()
        app.button[[b.label for b in app.button].index("Lưu hồ sơ và xem mức tham khảo")].click().run()
        self.assertIn("Bạn chưa điền", " ".join(e.value for e in app.error))

    def test_log_food_water_and_delete(self):
        code = saved_user()
        app = start(code)
        app.selectbox(key="log_food").set_value("trứng gà")
        app.number_input(key="log_grams").set_value(200)
        app.button(key="add_food_btn").click().run()
        app.button(key="water_250").click().run()
        self.assertFalse(app.exception)
        data = storage.load(code)
        self.assertEqual(data["diary"][0]["kcal"], 286)
        self.assertEqual(list(data["water"].values()), [250])
        self.assertIn("1 ngày", [m.value for m in app.metric])
        app.button(key=f"del_{data['diary'][0]['id']}").click().run()
        self.assertEqual(storage.load(code)["diary"], [])

    def test_log_sample_meal_from_photo_tab(self):
        code = saved_user()
        app = start(code)
        app.button(key="sample_meal_btn").click().run()
        app.button(key="log_photo_btn").click().run()
        self.assertFalse(app.exception)
        self.assertIn("(ví dụ)", storage.load(code)["diary"][0]["name"])

    def test_saved_fridge_feeds_suggestions(self):
        today = tracker.today()
        code = saved_user(fridge=[
            inventory.new_item("trứng gà", 300, today + timedelta(days=1)),
            inventory.new_item("cà chua", 300)])
        app = start(code)
        self.assertFalse(app.exception)
        self.assertIn("Sắp hết hạn", " ".join(w.value for w in app.warning))
        self.assertIn("Đã chọn 2 nguyên liệu", " ".join(m.value for m in app.markdown))
        self.assertTrue([b for b in app.button if b.label == "Đã nấu món này"])

    def test_confirm_scanned_groceries(self):
        code = saved_user(fridge=[inventory.new_item("gạo trắng", 500)])  # không ghi hạn dùng
        app = start(code, groceries=[{"Tên": "trứng gà", "Gram": 300.0, "Hạn dùng": tracker.today()}])
        app.button(key="scan_add").click().run()
        self.assertFalse(app.exception)
        self.assertEqual([(i["name"], i["grams"]) for i in storage.load(code)["fridge"]],
                         [("gạo trắng", 500), ("trứng gà", 300)])

    def test_cooked_photo_dish_is_deducted_once(self):
        code = saved_user(fridge=[inventory.new_item("gạo trắng", 500)])
        app = start(code)
        app.button(key="sample_meal_btn").click().run()
        app.button(key="meal_1_confirm").click().run()
        self.assertFalse(app.exception)
        left = storage.load(code)["fridge"][0]["grams"]
        self.assertLess(left, 500)  # cơm được quy ra gạo
        app.run()
        self.assertNotIn("meal_1_confirm", [b.key for b in app.button])  # không trừ được lần hai
        self.assertEqual(storage.load(code)["fridge"][0]["grams"], left)

    def test_chat_shares_profile_only_when_allowed(self):
        code = saved_user()
        for share in (False, True):
            app = start(code, key="khoa-gia")
            if share:
                app.toggle(key="chat_share").set_value(True).run()
            fake = FakeClient("Chào bạn")
            seen = []
            original = fake.generate_content
            fake.generate_content = lambda model, contents, config: (
                seen.append(config.system_instruction) or original(model, contents, config))
            with patch("ai_client.create_client", return_value=fake):
                app.chat_input(key="chat_input").set_value("Calo là gì?").run()
            self.assertFalse(app.exception)
            self.assertEqual(app.session_state["chat"][-1]["text"], "Chào bạn")
            self.assertEqual("170 cm" in seen[0], share)


class NewAITest(unittest.TestCase):
    def photo(self):
        output = io.BytesIO()
        Image.new("RGB", (20, 20), "white").save(output, format="PNG")
        return output.getvalue()

    def test_groceries_drop_empty_rows(self):
        answer = json.dumps({"is_food": True, "items": [
            {"name": "trứng gà", "grams": 300, "shelf_days": 14}, {"name": "", "grams": 10, "shelf_days": 1},
            {"name": "cà chua", "grams": 0, "shelf_days": 5}]})
        result, info = ai_client.detect_groceries(FakeClient(answer), self.photo(), ["trứng gà"])
        self.assertEqual([i.name for i in result.items], ["trứng gà"])
        self.assertEqual(info["prompt_version"], config.PROMPT_VERSION)


if __name__ == "__main__":
    unittest.main()
