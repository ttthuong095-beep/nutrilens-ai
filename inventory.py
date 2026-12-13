"""Tủ lạnh đã lưu: thêm đồ, hạn dùng, trừ nguyên liệu sau khi nấu. Không dùng AI."""
import uuid
from datetime import date

import nutrition

SOON_DAYS = 3  # còn từ 3 ngày trở xuống thì báo "sắp hết hạn"

# Món đã nấu -> thực phẩm sống tương ứng trong tủ lạnh.
# Quy đổi theo năng lượng: nấu lên chủ yếu thêm hoặc bớt nước, calo gần như không đổi.
# Ví dụ 130 g cơm (169 kcal) ≈ 46 g gạo.
COOKED_TO_RAW = {
    "cơm trắng": "gạo trắng", "cơm gạo lứt": "gạo lứt", "cơm nếp": "gạo nếp",
    "mì ý chín": "mì ý khô", "trứng gà luộc": "trứng gà", "trứng gà chiên": "trứng gà",
    "thịt heo nạc chín": "thịt heo nạc", "thịt bò chín": "thịt bò", "ức gà chín": "ức gà",
    "thịt gà chín": "thịt gà", "tôm chín": "tôm", "cá rô phi chín": "cá rô phi",
    "rau muống luộc": "rau muống", "khoai lang luộc": "khoai lang",
}


def canonical(name: str, table: dict) -> str:
    """Tên chuẩn để so khớp: "trứng", "hột gà" đều thành "trứng gà"."""
    food = nutrition.find_food(name, table)
    return food.name if food else nutrition.normalize(name)


def new_item(name: str, grams: float, expiry=None, added: date = None) -> dict:
    return {
        "id": uuid.uuid4().hex[:10], "name": str(name).strip().lower(), "grams": round(float(grams), 1),
        "expiry": expiry.isoformat() if isinstance(expiry, date) else expiry or None,
        "added": (added or date.today()).isoformat(),
    }


def add_items(fridge: list, items: list, table: dict) -> list:
    """Thêm đồ mới. Cùng loại và cùng hạn dùng thì cộng gram."""
    result = [dict(item) for item in fridge]
    for new in items:
        for old in result:
            if canonical(old["name"], table) == canonical(new["name"], table) and old["expiry"] == new["expiry"]:
                old["grams"] = round(old["grams"] + new["grams"], 1)
                break
        else:
            result.append(dict(new))
    return result


def days_left(item: dict, day: date):
    """Còn bao nhiêu ngày đến hạn (âm = đã quá hạn). Không ghi hạn thì trả về None."""
    if not item.get("expiry"):
        return None
    return (date.fromisoformat(item["expiry"]) - day).days


def expired(fridge: list, day: date) -> list:
    return [i for i in fridge if days_left(i, day) is not None and days_left(i, day) < 0]


def expiring(fridge: list, day: date, within: int = SOON_DAYS) -> list:
    """Đồ còn dùng được nhưng sắp hết hạn, gấp nhất đứng trước."""
    soon = [i for i in fridge if days_left(i, day) is not None and 0 <= days_left(i, day) <= within]
    return sorted(soon, key=lambda item: days_left(item, day))


def usable(fridge: list, day: date) -> list:
    """Đồ chưa quá hạn, đồ gấp đứng trước."""
    fresh = [i for i in fridge if days_left(i, day) is None or days_left(i, day) >= 0]
    return sorted(fresh, key=lambda i: days_left(i, day) if i.get("expiry") else 10_000)


def entries_for_ai(fridge: list, day: date) -> list:
    soon = {item["id"] for item in expiring(fridge, day)}
    return [f"{item['name']} {item['grams']:g} g" + (" (sắp hết hạn)" if item["id"] in soon else "")
            for item in usable(fridge, day)]


def _as_stored(name: str, grams: float, stored: set, table: dict):
    """Đổi nguyên liệu đã nấu về dạng đang cất trong tủ (nếu cần)."""
    key = canonical(name, table)
    if key in stored:
        return key, grams
    raw = COOKED_TO_RAW.get(key)
    if raw in stored:
        cooked_food, raw_food = nutrition.find_food(key, table), nutrition.find_food(raw, table)
        return raw, grams * cooked_food.kcal_per_100g / raw_food.kcal_per_100g
    return key, grams


def plan_deduction(fridge: list, used: list, day: date, table: dict) -> list:
    """Lên danh sách cần trừ từ các nguyên liệu vừa nấu. used: [(tên, gram)].

    Đồ sắp hết hạn bị trừ trước. Nguyên liệu không có trong tủ thì bỏ qua.
    """
    stock = usable(fridge, day)
    stored = {canonical(item["name"], table) for item in stock}
    needed = {}
    for name, grams in used:
        key, amount = _as_stored(name, grams, stored, table)
        needed[key] = needed.get(key, 0) + amount
    plan = []
    for item in stock:
        key = canonical(item["name"], table)
        take = min(needed.get(key, 0), item["grams"])
        if take >= 0.5:
            plan.append({"id": item["id"], "name": item["name"], "have": item["grams"],
                         "deduct": round(take, 1)})
            needed[key] -= take
    return plan


def apply_deduction(fridge: list, plan: list) -> list:
    """Trừ theo danh sách; món nào còn dưới 1 g thì bỏ khỏi tủ."""
    deduct = {row["id"]: max(float(row["deduct"]), 0) for row in plan}
    result = []
    for item in fridge:
        left = round(item["grams"] - deduct.get(item["id"], 0), 1)
        if left >= 1:
            result.append({**item, "grams": left})
    return result
