"""Chạy thử giao diện trong bộ nhớ (không mở trình duyệt, không cần khóa API)."""
import json
import logging
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

from streamlit.testing.v1 import AppTest

import config
from test_ai_client import FakeClient

# Kiểm thử ghi dữ liệu người dùng vào thư mục tạm, không đụng user_data/ thật
config.USER_DATA_DIR = Path(tempfile.mkdtemp(prefix="nutrilens_test_"))

logging.getLogger("nutrilens").setLevel(logging.CRITICAL)


def start_app():
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=30)
    app.secrets["GEMINI_API_KEY"] = ""  # giả lập chưa có khóa, kể cả khi máy đã có secrets.toml
    app.session_state["skip_profile"] = True  # bỏ qua màn hỏi hồ sơ
    return app.run()


def texts(elements):
    return " | ".join(element.value for element in elements)


def metric(app, label):
    return next((m.value for m in app.metric if label in m.label), None)


class AppSmokeTest(unittest.TestCase):
    def test_opens_without_api_key(self):
        app = start_app()
        self.assertFalse(app.exception)
        self.assertIn("Chưa có khóa Gemini API", texts(app.info))
        self.assertEqual([t.label for t in app.tabs], [
            "🏠 Hôm nay", "📷 Chụp món ăn", "🧊 Tủ lạnh của tôi", "⚖️ So sánh", "📊 Báo cáo",
            "💬 Trợ lý AI", "👤 Hồ sơ"])

    def test_sample_meal_and_allergy(self):
        app = start_app()
        app.button(key="sample_meal_btn").click().run()
        self.assertFalse(app.exception)
        self.assertIn("Ví dụ minh họa", texts(app.info))
        self.assertIsNotNone(metric(app, "Calo mỗi người"))
        self.assertIn("Trong giới hạn", texts(app.success))
        before = metric(app, "Calo cả đĩa")

        slider = next(s for s in app.slider if s.label.startswith("Cơm trắng"))
        slider.set_value(600).run()
        self.assertNotEqual(metric(app, "Calo cả đĩa"), before)  # calo đổi ngay

        app.multiselect(key="allergies").select("Tôm / hải sản").run()
        self.assertIn("Có chất gây dị ứng", texts(app.error))

    def test_over_limit(self):
        app = start_app()
        app.number_input(key="people").set_value(1).run()
        app.button(key="sample_meal_btn").click().run()
        self.assertIn("Vượt giới hạn", texts(app.warning))

    def test_buttons_explain_what_is_missing(self):
        app = start_app()
        app.button(key="analyze_btn").click().run()
        self.assertIn("Chưa có ảnh", texts(app.warning))
        app.button(key="suggest_btn").click().run()
        self.assertIn("Hãy nhập nguyên liệu", texts(app.warning))      # REC07
        app.text_area(key="fridge_text").set_value("khoai tây 200 g").run()
        app.button(key="suggest_btn").click().run()                    # REC03: 1 nguyên liệu là được
        self.assertIn("Chưa có khóa API", texts(app.error))

    def test_bad_amounts(self):
        app = start_app()
        app.text_area(key="fridge_text").set_value("cơm chín -100 g; trứng 50 g").run()
        self.assertIn("Khối lượng không hợp lệ", texts(app.error))
        with patch("ai_client.suggest_recipes") as ai:
            app.button(key="suggest_btn").click().run()
            ai.assert_not_called()                                     # REC09
        self.assertIn("Chưa gọi AI", texts(app.warning))
        app.text_area(key="fridge_text").set_value("cơm chín 0 g; trứng luộc 50 g").run()
        self.assertIn("Đã bỏ dòng khối lượng 0", texts(app.info))      # REC10
        self.assertIn("Đã chọn 1 nguyên liệu", texts(app.markdown))

    def test_student_corner_works_without_key(self):
        app = start_app()
        app.text_area(key="fridge_text").set_value("trứng, cà chua").run()
        self.assertFalse(app.exception)
        self.assertIn("Góc sinh viên tiết kiệm", " | ".join(s.value for s in app.subheader))
        self.assertIn("3 món nấu được ngay", texts(app.success))
        self.assertIn("Mua thêm một chút", texts(app.markdown))
        self.assertIn("Chỉ mua thêm 1 thứ", texts(app.markdown))

        app.radio(key="max_buy").set_value(0).run()
        self.assertNotIn("Mua thêm một chút", texts(app.markdown))

    def ask_ai(self, text, *answers):
        """Bấm Gợi ý món với "AI giả" trả về lần lượt các câu trả lời trong answers."""
        app = start_app()
        app.secrets["GEMINI_API_KEY"] = "khoa-gia"
        app.text_area(key="fridge_text").set_value(text).run()
        with patch("ai_client.create_client", return_value=FakeClient(*answers)):
            app.button(key="suggest_btn").click().run()
        self.assertFalse(app.exception)
        return app

    def test_ai_timeout_keeps_input_and_can_retry(self):  # REC15
        app = self.ask_ai("trứng 2, cà chua 1", TimeoutError(), TimeoutError(), TimeoutError())
        self.assertIn("AI chưa trả lời được", texts(app.error))
        self.assertEqual(app.text_area(key="fridge_text").value, "trứng 2, cà chua 1")
        self.assertNotIn("Món gợi ý cho bạn", " | ".join(s.value for s in app.subheader))
        good = json.dumps({"not_food": [], "assumptions": ["2 quả trứng ≈ 100 g"], "recipes": [{
            "name": "Trứng xào cà chua", "time_minutes": 10, "servings": 2, "steps": ["Xào."],
            "ingredients": [{"name": "trứng gà", "grams": 100}, {"name": "cà chua", "grams": 100}]}]})
        with patch("ai_client.create_client", return_value=FakeClient(good)):
            app.button(key="suggest_btn").click().run()                # thử lại
        self.assertFalse(app.exception)
        self.assertIn("Món gợi ý cho bạn", " | ".join(s.value for s in app.subheader))
        self.assertIn("2 quả trứng ≈ 100 g", texts(app.markdown))
        self.assertIn("🧾 Chi tiết kiểm thử", [e.label for e in app.expander])

    def test_not_food(self):  # REC08
        answer = json.dumps({"recipes": [], "assumptions": [], "not_food": ["ốc vít", "giấy", "pin"]})
        app = self.ask_ai("ốc vít, giấy, pin", answer)
        self.assertIn("Hãy nhập thực phẩm", texts(app.error))

    def test_dark_photo_and_guessed_ingredient(self):
        app = start_app()
        app.session_state["meal"] = {
            "id": 1, "sample": False, "time": "2026-12-05T20:00:00", "inputs": {"tep_anh": "a.jpg"},
            "info": {"model": "m", "prompt_version": "v", "raw": "{}"},
            "data": {"is_food": True, "image_clear": False, "dish_name": "Cơm", "ingredients": [
                {"name": "dầu ăn", "grams_min": 5, "grams_max": 10, "visible": False}]}}
        app.run()
        self.assertFalse(app.exception)
        self.assertIn("Ảnh hơi tối hoặc mờ", texts(app.warning))
        self.assertIn("Dầu ăn (đoán) (gram)", [s.label for s in app.slider])
        self.assertIn("🧾 Chi tiết kiểm thử", [e.label for e in app.expander])

    def test_vegetarian_hides_meat_dishes(self):
        app = start_app()
        app.checkbox(key="vegetarian").check().run()
        app.text_area(key="fridge_text").set_value("trứng, thịt heo").run()
        self.assertFalse(app.exception)
        self.assertIn("không phải đồ chay", texts(app.warning))
        self.assertNotIn("Trứng chiên thịt băm", " | ".join(s.value for s in app.subheader))

    def test_sample_recipes(self):
        app = start_app()
        app.button(key="sample_recipes_btn").click().run()
        self.assertFalse(app.exception)
        labels = [e.label for e in app.expander]
        self.assertEqual(labels.count("🥬 Nguyên liệu"), 3)
        self.assertEqual(labels.count("👩‍🍳 Các bước"), 3)


if __name__ == "__main__":
    unittest.main()
