"""Test cho rules.py và dữ liệu ví dụ."""
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import config
import nutrition
import rules
from schemas import MealAnalysis, Recipe, RecipeBook, RecipeIngredient, RecipeList

SEAFOOD, PEANUT, MILK, EGG, SOY, GLUTEN = rules.ALLERGENS


def recipe(name="Món thử", ingredients=(("cơm", 200),), minutes=10, servings=1, steps=()):
    return Recipe(
        name=name, time_minutes=minutes, servings=servings, steps=list(steps),
        ingredients=[RecipeIngredient(name=n, grams=g) for n, g in ingredients],
    )


class AllergyTest(unittest.TestCase):
    def check(self, allergen, flagged=(), safe=()):
        for text in flagged:
            self.assertTrue(rules.text_has_allergen(text, allergen), f"{text} phải bị bắt")
        for text in safe:
            self.assertFalse(rules.text_has_allergen(text, allergen), f"{text} bị bắt nhầm")

    def test_seafood_includes_other_names(self):
        self.check(SEAFOOD,
                   flagged=["tôm", "tôm khô", "mắm tôm", "mắm ruốc", "nước mắm", "mực ống", "cá basa"],
                   safe=["cà chua", "cải thảo", "tép tỏi", "băm 2 tép", "nấm sò", "ruốc heo", "đậu hũ"])

    def test_other_groups(self):
        self.check(PEANUT, flagged=["đậu phụng rang", "lạc", "bơ đậu phộng"], safe=["đậu phụ", "bơ lạt"])
        self.check(MILK, flagged=["sữa đặc", "bơ", "phô mai"], safe=["sữa đậu nành", "quả bơ", "nước cốt dừa"])
        self.check(EGG, flagged=["hột vịt lộn", "sốt mayonnaise"], safe=["cà tím"])
        self.check(SOY, flagged=["đậu phụ", "sữa đậu nành", "xì dầu"], safe=["đậu phụng", "cháo"])
        self.check(GLUTEN, flagged=["bánh mì", "mì gói", "nước tương"], safe=["khoai mì", "mì chính", "bún"])

    def test_alias_is_checked_through_the_table(self):
        table = nutrition.load_table()
        # "dăm bông" không phải hải sản; "yaourt" là sữa chua
        self.assertEqual(rules.find_allergens(["dăm bông"], [SEAFOOD], table), {})
        self.assertIn(MILK, rules.find_allergens(["da ua"], [MILK], table))


class IngredientInputTest(unittest.TestCase):
    def test_parse_quantities(self):
        self.assertEqual(
            rules.parse_ingredients("2 quả trứng, 2 quả cà chua, 1 bìa đậu hũ…"),
            ["trứng", "cà chua", "đậu hũ"])
        self.assertEqual(
            rules.parse_ingredients("200g thịt heo\nba chỉ; 1 quả bơ, 2 gói mì gói, trứng, Trứng"),
            ["thịt heo", "ba chỉ", "quả bơ", "mì gói", "trứng"])
        self.assertEqual(rules.parse_ingredients("  "), [])

    def test_available(self):
        table = nutrition.load_table()
        owned = ["trứng", "thịt heo", "gà"]
        self.assertTrue(rules.is_available("trứng gà", owned, table))
        self.assertTrue(rules.is_available("thịt heo xay", owned, table))
        self.assertTrue(rules.is_available("muối", owned, table))      # gia vị cơ bản
        self.assertFalse(rules.is_available("cà chua", owned, table))
        self.assertFalse(rules.is_available("trứng vịt", ["gà"], table))


class QuantityTest(unittest.TestCase):
    def test_quantity_after_the_name(self):
        parsed = rules.parse_input("cơm chín 150 g; trứng: 2 quả; gạo 200, dầu ô liu 10g, bí đỏ 1,5 kg")
        self.assertEqual(parsed["names"], ["cơm chín", "trứng", "gạo", "dầu ô liu", "bí đỏ"])
        self.assertEqual(parsed["entries"][:2], ["cơm chín 150 g", "trứng: 2 quả"])
        self.assertEqual((parsed["negative"], parsed["zero"]), ([], []))

    def test_negative_is_invalid(self):  # REC09
        parsed = rules.parse_input("cơm chín -100 g; trứng 50 g")
        self.assertEqual((parsed["negative"], parsed["names"]), (["cơm chín -100 g"], ["trứng"]))
        self.assertEqual(rules.parse_input("trứng - 2 quả")["negative"], [])  # gạch để ngăn cách

    def test_zero_is_removed(self):  # REC10
        parsed = rules.parse_input("cơm chín 0 g; trứng luộc 50 g, đường 0,5 kg, 10 g muối")
        self.assertEqual(parsed["zero"], ["cơm chín 0 g"])
        self.assertEqual(parsed["names"], ["trứng luộc", "đường", "muối"])

    def test_not_food(self):  # REC08
        self.assertTrue(rules.all_not_food(["ốc vít", "giấy", "pin"], ["ốc vít", "giấy", "pin"]))
        self.assertFalse(rules.all_not_food(["trứng", "pin"], ["pin"]))
        self.assertFalse(rules.all_not_food(["cá"], ["cái kéo"]))
        self.assertFalse(rules.all_not_food(["trứng"], []))


class VegetarianTest(unittest.TestCase):
    def test_meat_and_fish_words(self):
        for text in ["thịt heo", "đùi gà", "cá basa", "tôm khô", "nước mắm", "dầu hào", "lạp xưởng",
                     "trứng vịt lộn", "hạt nêm"]:
            self.assertTrue(rules.text_has_meat(text), f"{text} phải bị bắt")
        for text in ["nước mắm chay", "sườn non chay", "thịt ba chỉ chay", "hạt nêm nấm", "trứng gà",
                     "nấm đùi gà", "đậu hũ", "cà chua", "rau diếp cá", "phi 2 tép tỏi", "cơm", "nước tương"]:
            self.assertFalse(rules.text_has_meat(text), f"{text} bị bắt nhầm")

    def test_recipes_with_meat_are_removed(self):  # REC04
        table = nutrition.load_table()
        dishes = [recipe("Bắp cải xào", (("bắp cải", 200), ("dầu ăn", 5))),
                  recipe("Bắp cải xào thịt", (("bắp cải", 200), ("thịt heo", 50))),
                  recipe("Bắp cải luộc", (("bắp cải", 200),), steps=["Chấm nước mắm."]),
                  recipe("Đậu hũ kho", (("đậu hũ", 150), ("nước mắm chay", 10)))]
        accepted, rejected = rules.filter_recipes(
            dishes, table, 600, 30, [], 1, ["bắp cải", "đậu hũ"], vegetarian=True)
        self.assertEqual({r["recipe"].name for r in accepted}, {"Bắp cải xào", "Đậu hũ kho"})
        self.assertTrue(all(r["reasons"] == ["meat"] for r in rejected))

    def test_student_book(self):
        table = nutrition.load_table()
        book = RecipeBook.model_validate_json(config.STUDENT_RECIPES.read_text(encoding="utf-8")).recipes
        results = rules.suggest_from_book(
            book, table, ["trứng", "đậu hũ", "cà chua", "thịt heo xay"], 600, 30, [], 1, vegetarian=True)
        names = {r["recipe"].name for r in results}
        self.assertIn("Cà chua xào trứng", names)
        self.assertIn("Đậu hũ kho nước tương", names)
        self.assertNotIn("Trứng chiên thịt băm", names)
        self.assertNotIn("Đậu hũ sốt cà chua", names)  # dùng nước mắm


class FilterTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.table = nutrition.load_table()
        data = json.loads(config.SAMPLE_RECIPES.read_text(encoding="utf-8"))
        cls.fridge = data["fridge"]
        cls.recipes = RecipeList.model_validate(data).recipes

    def run_filter(self, max_kcal=600, max_time=30, allergies=(), recipes=None):
        return rules.filter_recipes(
            recipes or self.recipes, self.table, max_kcal, max_time, list(allergies), 2, self.fridge)

    def test_default_conditions_keep_three(self):
        accepted, rejected = self.run_filter()
        self.assertEqual(len(accepted), 3)
        reasons = {r["recipe"].name: r["reasons"] for r in rejected}
        self.assertEqual(reasons["Đậu hũ nhồi thịt sốt cà"], ["time"])
        self.assertEqual(reasons["Cơm chiên trứng thịt băm"], ["calories"])
        for item in accepted:
            self.assertLessEqual(item["kcal_per_person"], 600)
            self.assertLessEqual(item["recipe"].time_minutes, 30)
            self.assertEqual(item["to_buy"], [])

    def test_allergy_removes_recipes(self):
        accepted, _ = self.run_filter(allergies=[EGG])
        self.assertEqual([r["recipe"].name for r in accepted], ["Đậu hũ sốt cà chua"])

    def test_allergen_hidden_in_steps(self):
        hidden = recipe(steps=["Nêm thêm nước mắm."])
        accepted, rejected = self.run_filter(allergies=[SEAFOOD], recipes=[hidden])
        self.assertEqual(accepted, [])
        self.assertEqual(rejected[0]["reasons"], ["allergy"])

    def test_not_enough_data(self):
        unknown = recipe(ingredients=(("thịt rồng", 300), ("cơm", 100)))
        _, rejected = self.run_filter(recipes=[unknown])
        self.assertEqual(rejected[0]["reasons"], ["data"])

    def test_calories_are_per_serving(self):
        two = recipe(ingredients=(("cơm", 400),), servings=2)
        accepted, _ = self.run_filter(recipes=[two])
        self.assertAlmostEqual(accepted[0]["kcal_per_person"], 260)


class StudentBookTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.table = nutrition.load_table()
        cls.book = RecipeBook.model_validate_json(config.STUDENT_RECIPES.read_text(encoding="utf-8")).recipes

    def suggest(self, owned, allergies=(), pantry=rules.PANTRY, max_time=30):
        results = rules.suggest_from_book(
            self.book, self.table, owned, 600, max_time, list(allergies), 1, pantry)
        return {r["recipe"].name: r for r in results}, results

    def test_book_has_numbers_for_every_ingredient(self):
        names = [i.name for r in self.book for i in r.ingredients]
        self.assertEqual(nutrition.calculate([(n, 1) for n in names], 1, self.table)["missing"], [])
        self.assertEqual(len({r.name for r in self.book}), len(self.book))

    def test_ready_to_cook_without_buying(self):
        found, results = self.suggest(["trứng", "cà chua"])
        ready = {name for name, r in found.items() if not r["to_buy"]}
        self.assertEqual(ready, {"Cà chua xào trứng", "Canh cà chua trứng", "Trứng chiên hành"})
        self.assertEqual(found["Trứng chiên hành"]["extras"], ["hành lá"])   # không bắt mua
        self.assertEqual(found["Bánh mì trứng"]["to_buy"], ["bánh mì"])
        counts = [len(r["to_buy"]) for r in results]
        self.assertEqual(counts, sorted(counts))                            # ít phải mua đứng trước

    def test_every_dish_uses_something_you_have(self):
        found, _ = self.suggest(["trứng"])
        for item in found.values():
            self.assertTrue(any("trứng" in i.name for i in item["recipe"].ingredients), item["recipe"].name)

    def test_without_seasonings_they_must_be_bought(self):
        found, _ = self.suggest(["trứng"], pantry=rules.NO_PANTRY)
        self.assertEqual(found["Trứng chiên hành"]["to_buy"], ["dầu ăn", "nước mắm"])

    def test_chicken_means_any_cut(self):
        found, _ = self.suggest(["gà"])
        self.assertEqual(found["Ức gà áp chảo"]["to_buy"], [])
        self.assertEqual(found["Gà kho gừng"]["to_buy"], ["gừng"])
        self.assertNotIn("Trứng chiên hành", found)

    def test_allergy_and_time(self):
        found, _ = self.suggest(["trứng", "cà chua", "đậu hũ"], allergies=[EGG])
        for item in found.values():
            self.assertFalse(any("trứng" in i.name for i in item["recipe"].ingredients))
        quick, _ = self.suggest(["trứng", "gạo"], max_time=15)
        self.assertNotIn("Cháo trứng", quick)

    def test_best_single_purchase(self):
        _, results = self.suggest(["trứng"])
        tips = dict(rules.best_purchases(results))
        self.assertEqual(set(tips["cà chua"]), {"Cà chua xào trứng", "Canh cà chua trứng"})

    def test_ai_results_respect_buy_limit(self):
        needs_two = recipe(ingredients=(("cơm", 100), ("cà rốt", 50), ("trứng gà", 50)))
        accepted, rejected = rules.filter_recipes(
            [needs_two], self.table, 600, 30, [], 1, ["cơm"], max_buy=1)
        self.assertEqual((accepted, rejected[0]["reasons"]), ([], ["buy"]))


class SampleDataTest(unittest.TestCase):
    def test_samples_only_use_ingredients_with_numbers(self):
        table = nutrition.load_table()
        meal = MealAnalysis.model_validate_json(config.SAMPLE_MEAL.read_text(encoding="utf-8"))
        recipes = RecipeList.model_validate_json(config.SAMPLE_RECIPES.read_text(encoding="utf-8"))
        names = [i.name for i in meal.ingredients]
        names += [i.name for r in recipes.recipes for i in r.ingredients]
        self.assertEqual(nutrition.calculate([(n, 1) for n in names], 1, table)["missing"], [])


if __name__ == "__main__":
    unittest.main()
