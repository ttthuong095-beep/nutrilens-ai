"""Test cho nutrition.py. Chạy: python -m unittest discover -s tests -v"""
import sys
import unicodedata
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import nutrition


class NutritionTableTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.table = nutrition.load_table()

    def test_every_row_has_source_or_todo_mark(self):
        for food in set_of_foods(self.table):
            if food.kcal_per_100g is None:
                self.assertIn("CẦN ĐIỀN", food.source, food.name)
            else:
                self.assertTrue(food.source and "CẦN ĐIỀN" not in food.source, food.name)
                self.assertTrue(0 <= food.kcal_per_100g <= 910, food.name)

    def test_find_by_alias_case_and_unicode(self):
        self.assertEqual(nutrition.find_food("Hột Gà", self.table).name, "trứng gà")
        self.assertEqual(nutrition.find_food("đậu phụ", self.table).name, "đậu hũ")
        decomposed = unicodedata.normalize("NFD", "cà chua")
        self.assertEqual(nutrition.find_food(decomposed, self.table).name, "cà chua")

    def test_find_ignores_preparation_words(self):
        self.assertEqual(nutrition.find_food("thịt heo nạc thái lát", self.table).name, "thịt heo nạc")
        self.assertEqual(nutrition.find_food("tôm (đã bóc vỏ)", self.table).name, "tôm")

    def test_keeps_vietnamese_accents(self):
        self.assertEqual(nutrition.find_food("bơ", self.table).name, "bơ lạt")
        self.assertIsNone(nutrition.find_food("bo", self.table))

    def test_calorie_formula(self):
        rice = nutrition.find_food("cơm trắng", self.table).kcal_per_100g
        egg = nutrition.find_food("trứng gà", self.table).kcal_per_100g
        result = nutrition.calculate([("cơm trắng", 200), ("trứng gà", 100)], 2, self.table)
        expected_total = 200 * rice / 100 + 100 * egg / 100
        self.assertAlmostEqual(result["total"], expected_total)
        self.assertAlmostEqual(result["per_person"], expected_total / 2)
        self.assertEqual(result["missing"], [])

    def test_unknown_or_blank_values_are_not_guessed(self):
        result = nutrition.calculate([("thịt rồng", 100), ("mắm tôm", 20)], 1, self.table)
        self.assertEqual(result["total"], 0)
        self.assertEqual(result["missing"], ["thịt rồng", "mắm tôm"])

    def test_people_must_be_positive(self):
        with self.assertRaises(ValueError):
            nutrition.calculate([("cơm", 100)], 0, self.table)


class ReferenceCaseTest(unittest.TestCase):
    """CAL01–CAL03 trong tài liệu dữ liệu và kiểm thử của nhóm (dung sai 1 kcal)."""

    @classmethod
    def setUpClass(cls):
        cls.table = nutrition.load_table()

    def total(self, items, people=1):
        result = nutrition.calculate(items, people, self.table)
        self.assertEqual(result["missing"], [])
        return result

    CAL01 = [("cơm chín", 150), ("trứng luộc", 50), ("cà chua sống", 100)]

    def test_cal01(self):
        self.assertAlmostEqual(self.total(self.CAL01)["total"], 290.5, delta=1)

    def test_cal02_adds_olive_oil(self):
        self.assertAlmostEqual(self.total(self.CAL01 + [("dầu ô liu", 10)])["total"], 378.9, delta=1)

    def test_cal03_two_servings(self):
        result = self.total([("cà rốt", 100), ("khoai tây", 200), ("hành tây", 50)], people=2)
        self.assertAlmostEqual(result["total"], 215, delta=1)
        self.assertAlmostEqual(result["per_person"], 107.5, delta=1)

    def test_tofu_matches_team_document(self):
        self.assertEqual(nutrition.find_food("đậu phụ", self.table).kcal_per_100g, 76)
        self.assertEqual(nutrition.find_food("đậu hũ cứng", self.table).kcal_per_100g, 144)


def set_of_foods(table):
    return {food.name: food for food in table.values()}.values()


if __name__ == "__main__":
    unittest.main()
