"""Đọc bảng dinh dưỡng data/nutrition.csv và tính calo.

Công thức (calo mỗi người):   E = (1/n) × Σ  m_i × e_i / 100
    n   : số người ăn
    m_i : khối lượng nguyên liệu i (gram)
    e_i : năng lượng của nguyên liệu i (kcal trên 100 g), lấy từ bảng
"""
import csv
import re
import unicodedata
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

import config

# Các từ chỉ cách cắt, sơ chế. Nếu tìm đúng tên không ra thì bỏ các từ này rồi tìm lại,
# ví dụ "thịt heo nạc thái lát" -> "thịt heo nạc".
PREP_WORDS = [
    "thái lát", "thái sợi", "thái nhỏ", "cắt lát", "cắt nhỏ", "cắt khúc", "cắt miếng",
    "xắt lát", "xắt nhỏ", "băm nhỏ", "tươi", "sống", "chín", "luộc", "hấp",
]


@dataclass
class Food:
    """Một dòng trong bảng dinh dưỡng."""
    name: str
    aliases: List[str]
    kcal_per_100g: Optional[float]  # None = nhóm chưa điền số
    source: str


def normalize(text: str) -> str:
    """Chuẩn hóa tên để so sánh: viết thường, bỏ dấu câu, gộp khoảng trắng.

    Giữ nguyên dấu tiếng Việt (vì "bò" khác "bơ").
    """
    text = unicodedata.normalize("NFC", str(text)).lower()
    text = re.sub(r"[()\[\],.;:/\-+]", " ", text)
    return " ".join(text.split())


def load_table(path=config.NUTRITION_CSV) -> Dict[str, Food]:
    """Đọc file CSV, trả về từ điển: tên (hoặc tên gọi khác) -> Food."""
    table: Dict[str, Food] = {}
    with open(path, encoding="utf-8-sig", newline="") as file:
        for row in csv.DictReader(file):
            kcal_text = (row["kcal_per_100g"] or "").strip().replace(",", ".")
            food = Food(
                name=row["name"].strip(),
                aliases=[a.strip() for a in (row["aliases"] or "").split(";") if a.strip()],
                kcal_per_100g=float(kcal_text) if kcal_text else None,
                source=(row["source"] or "").strip(),
            )
            for key in [food.name] + food.aliases:
                key = normalize(key)
                if key in table and table[key] is not food:
                    raise ValueError(f"nutrition.csv: tên '{key}' bị trùng ở hai dòng")
                table[key] = food
    return table


def food_names(table: Dict[str, Food]) -> List[str]:
    """Danh sách tên chính trong bảng (gửi cho AI để AI dùng đúng tên)."""
    return list(dict.fromkeys(food.name for food in table.values()))


def find_food(name: str, table: Dict[str, Food]) -> Optional[Food]:
    """Tìm nguyên liệu theo tên hoặc tên gọi khác. Không tìm được thì trả về None."""
    key = normalize(name)
    if key in table:
        return table[key]
    # Thử lại: bỏ phần trong ngoặc và các từ chỉ cách sơ chế
    short = normalize(re.sub(r"\(.*?\)", " ", str(name)))
    if short in table:
        return table[short]
    for word in PREP_WORDS:
        short = re.sub(rf"(?<!\S){word}(?!\S)", " ", short)
    short = " ".join(short.split())
    return table.get(short)


def calculate(ingredients: List[Tuple[str, float]], people: int, table: Dict[str, Food]) -> dict:
    """Tính calo cho cả đĩa và cho mỗi người.

    ingredients: danh sách (tên nguyên liệu, số gram).
    Nguyên liệu không có số liệu thì KHÔNG đoán, chỉ ghi vào danh sách "missing".
    """
    if people < 1:
        raise ValueError("Số người ăn phải từ 1 trở lên")
    total = 0.0
    rows = []
    missing = []
    for name, grams in ingredients:
        food = find_food(name, table)
        if food is None or food.kcal_per_100g is None:
            missing.append(name)
            rows.append({
                "name": name, "grams": grams, "matched": food.name if food else None,
                "kcal_per_100g": None, "kcal": None,
                "source": food.source if food else "Chưa có trong bảng",
            })
            continue
        kcal = grams * food.kcal_per_100g / 100   # m_i × e_i / 100
        total += kcal
        rows.append({
            "name": name, "grams": grams, "matched": food.name,
            "kcal_per_100g": food.kcal_per_100g, "kcal": kcal, "source": food.source,
        })
    return {
        "total": total,
        "per_person": total / people,   # chia cho n
        "rows": rows,
        "missing": missing,
    }
