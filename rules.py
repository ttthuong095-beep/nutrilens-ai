"""Các luật lọc món do code Python tự kiểm tra (không giao cho AI):
calo mỗi người, thời gian nấu, dị ứng, và nguyên liệu người dùng đang có.
"""
import re
from typing import Dict, List, Optional

import nutrition
from nutrition import Food, find_food, normalize
from schemas import BookRecipe, Recipe, RecipeIngredient

# Mỗi nhóm dị ứng có:
#   keywords   : từ khóa nhận biết, gồm cả tên gọi khác (tôm -> tôm khô, mắm tôm...)
#   exceptions : cụm từ dễ nhầm, được bỏ ra trước khi tìm từ khóa
#   note       : mô tả ngắn để hiện trên giao diện và gửi cho AI
# Nguyên tắc: thà cảnh báo thừa còn hơn bỏ sót.
ALLERGENS = {
    "Tôm / hải sản": {
        "keywords": [
            "tôm", "tép", "ruốc", "mắm", "cua", "ghẹ", "mực", "bạch tuộc", "nghêu", "ngao",
            "sò", "hến", "ốc", "hàu", "vẹm", "chem chép", "bề bề", "hải sản", "hải sâm", "cá",
            "surimi", "dầu hào", "shrimp", "seafood", "fish", "oyster",
        ],
        "exceptions": [
            "ruốc heo", "ruốc thịt", "ruốc gà", "ruốc nấm", "tép tỏi", "tép sả", "tép hành",
            "tép chanh", "tép bưởi", "tép cam", "nấm sò", "ốc quế", "mực nước", "nước mắm chay",
            "mắm chay",
        ],
        "note": "tôm, cua, mực, ốc, cá, nước mắm, mắm tôm, dầu hào…",
    },
    "Đậu phộng": {
        "keywords": [
            "đậu phộng", "đậu phụng", "đậu phọng", "lạc", "dầu phộng", "peanut",
        ],
        "exceptions": [],
        "note": "đậu phộng (lạc), bơ đậu phộng, dầu phộng…",
    },
    "Sữa": {
        "keywords": [
            "sữa", "phô mai", "pho mát", "phó mát", "bơ", "kem tươi", "kem sữa", "whipping cream",
            "kem whipping", "yaourt", "da ua", "mozzarella", "cheese", "butter", "milk",
            "yogurt", "whey",
        ],
        "exceptions": [
            "sữa đậu nành", "sữa đậu", "sữa dừa", "sữa hạnh nhân", "sữa gạo", "sữa hạt",
            "sữa yến mạch", "quả bơ", "trái bơ", "bơ sáp", "bơ đậu phộng", "bơ lạc",
            "bơ hạt điều", "bơ hạnh nhân", "peanut butter",
        ],
        "note": "sữa, sữa đặc, sữa chua, phô mai, bơ, kem tươi…",
    },
    "Trứng": {
        "keywords": [
            "trứng", "lòng đỏ", "lòng trắng", "hột gà", "hột vịt", "ốp la", "mayonnaise", "mayo", "egg",
        ],
        "exceptions": [],
        "note": "trứng (hột gà, hột vịt), sốt mayonnaise…",
    },
    "Đậu nành": {
        "keywords": [
            "đậu nành", "đậu tương", "đậu hũ", "đậu hủ", "đậu phụ", "tàu hũ", "tàu hủ",
            "đậu khuôn", "sữa đậu", "nước tương", "xì dầu", "tương đen", "tương hột", "tương bần",
            "tương đậu", "miso", "chao", "hoisin", "tofu", "edamame",
        ],
        "exceptions": [],
        "note": "đậu hũ, sữa đậu nành, nước tương, chao, miso…",
    },
    "Gluten": {
        "keywords": [
            "mì", "mỳ", "bột mì", "lúa mì", "lúa mạch", "bánh mì", "nui", "spaghetti", "pasta",
            "bột chiên", "bánh bao", "hoành thánh", "há cảo", "sủi cảo", "bánh quy", "bánh ngọt",
            "bia", "nước tương", "xì dầu", "tương đen", "hoisin", "seitan",
        ],
        "exceptions": ["khoai mì", "củ mì", "bột khoai mì", "bánh khoai mì", "mì chính"],
        "note": "bột mì, bánh mì, mì, nui, nước tương, bột chiên giòn…",
    },
}

# Gia vị coi như nhà nào cũng có, không tính vào "cần mua thêm"
PANTRY = ["muối", "đường", "tiêu", "nước mắm", "nước tương", "dầu ăn", "hạt nêm", "bột ngọt", "nước lọc"]
NO_PANTRY = ["nước lọc"]  # khi người dùng chưa có gia vị: chỉ coi nước là có sẵn

# Gõ "gà" thì coi như có thịt gà, dùng được cho món cần phần nào của gà
CHICKEN_PARTS = ["đùi gà", "ức gà", "tỏi gà", "cánh gà"]

# Nếu nguyên liệu không có số liệu chiếm quá 30% khối lượng thì không tin được calo
MAX_MISSING_SHARE = 0.3

REASON_TEXT = {
    "allergy": "có chất gây dị ứng",
    "time": "nấu quá lâu",
    "calories": "vượt giới hạn calo",
    "data": "thiếu số liệu để tính calo",
    "buy": "phải mua thêm quá nhiều",
    "meat": "có thịt hoặc cá",
}


# ---------- Dị ứng ----------
def _remove_phrase(text: str, phrase: str) -> str:
    return re.sub(rf"(?<!\S){re.escape(phrase)}(?!\S)", " ", text)


def _has_phrase(text: str, phrase: str) -> bool:
    """Tìm nguyên từ: "cá" có trong "cá basa" nhưng không có trong "cà chua"."""
    return re.search(rf"(?<!\S){re.escape(phrase)}(?!\S)", text) is not None


def text_has_allergen(text: str, allergen: str) -> bool:
    """Đoạn chữ này có nhắc đến chất gây dị ứng không?"""
    info = ALLERGENS[allergen]
    text = normalize(text)
    # "băm 2 tép" (tỏi) không phải con tép
    text = re.sub(r"(?<!\S)(\d+|vài|mấy|một|hai|ba) tép(?!\S)", " ", text)
    for phrase in sorted(info["exceptions"], key=len, reverse=True):
        text = _remove_phrase(text, phrase)
    return any(_has_phrase(text, keyword) for keyword in info["keywords"])


def find_allergens(texts: List[str], selected: List[str], table: Dict[str, Food]) -> Dict[str, List[str]]:
    """Trả về {nhóm dị ứng: [những chỗ vi phạm]} cho các nhóm người dùng đã chọn.

    Mỗi tên được kiểm tra cả tên AI viết lẫn tên chính trong bảng dinh dưỡng.
    """
    found: Dict[str, List[str]] = {}
    for allergen in selected:
        for text in texts:
            food = find_food(text, table)
            candidates = [text] + ([food.name] if food else [])
            if any(text_has_allergen(c, allergen) for c in candidates):
                found.setdefault(allergen, []).append(text)
    return found


# ---------- Nguyên liệu người dùng đang có ----------
_QUANTITY = re.compile(
    r"^(?:(?:\d+(?:[.,/]\d+)?|một|nửa|vài)\s*"
    r"(?:(?!(?:quả|trái)\s+bơ)"
    r"(?:kg|gram|gr|g|ml|lít|quả|trái|bìa|miếng|gói|hộp|bó|con|cái|muỗng canh|muỗng cà phê|"
    r"muỗng|thìa|chén|bát|lạng|nhánh|ít|chút|ổ))?"
    r"|ít|chút)(?=\s)\s*"
)


_SEPARATORS = re.compile(r"(?<!\d),|,(?!\d)|[;\n]+")  # dấu phẩy giữa hai chữ số (1,5 kg) không tách
_UNITS = (r"(?:kg|gram|gr|g|ml|lít|quả|trái|bìa|miếng|gói|hộp|bó|con|cái|muỗng canh|muỗng cà phê|"
          r"muỗng|thìa|chén|bát|lạng|nhánh|củ|ổ|phần)")
# Số lượng đứng cuối: "cơm chín 150 g", "trứng: 2 quả", "gạo 200"
_TRAILING = re.compile(rf"\s*[-:–]?\s+\d+(?:[.,/]\d+)?\s*{_UNITS}?$")
# Dấu trừ dính liền số, ví dụ "-100 g" (còn "trứng - 2 quả" thì dấu gạch chỉ để ngăn cách)
_NEGATIVE = re.compile(r"(?<!\S)[-−–]\d")
# Số lượng bằng 0: "0 g", "0g", "0,0 kg"
_ZERO = re.compile(rf"(?<!\S)0+(?:[.,]0+)?\s*{_UNITS}?(?!\S)")


def parse_input(text: str) -> Dict[str, List[str]]:
    """Đọc ô nhập nguyên liệu và kiểm tra khối lượng.

    Trả về:
      names    : tên nguyên liệu đã bỏ số lượng, dùng để so với bảng và sổ món
      entries  : nguyên văn từng mục hợp lệ, còn số lượng, để gửi cho AI
      negative : mục có khối lượng âm (không hợp lệ)
      zero     : mục có khối lượng 0 (bỏ qua)
    """
    result: Dict[str, List[str]] = {"names": [], "entries": [], "negative": [], "zero": []}
    for part in _SEPARATORS.split(text or ""):
        part = part.strip(" .…•").lower()
        if _NEGATIVE.search(part):
            result["negative"].append(part)
            continue
        part = part.strip(" .…-•")
        if _ZERO.search(part):
            result["zero"].append(part)
            continue
        name = _TRAILING.sub("", _QUANTITY.sub("", part).strip()).strip()
        if name and not name.isdigit():
            result["names"].append(name)
            result["entries"].append(part)
    result["names"] = merge_ingredients(result["names"])
    result["entries"] = merge_ingredients(result["entries"])
    return result


def parse_ingredients(text: str) -> List[str]:
    """Tách ô nhập thành danh sách tên: "2 quả trứng, 1 bìa đậu hũ" -> ["trứng", "đậu hũ"]."""
    return parse_input(text)["names"]


def all_not_food(owned: List[str], not_food: List[str]) -> bool:
    """Mọi thứ người dùng nhập đều bị AI đánh dấu là không phải thực phẩm?"""
    banned = [normalize(item) for item in not_food if normalize(item)]
    return bool(owned) and all(
        any(_has_phrase(item, normalize(name)) or _has_phrase(normalize(name), item) for item in banned)
        for name in owned)


def uses_any(recipe: Recipe, banned: List[str]) -> bool:
    """Món có dùng thứ nào trong danh sách cấm (không phải thực phẩm) không?"""
    names = {normalize(item) for item in banned}
    return any(normalize(i.name) in names for i in recipe.ingredients)


# ---------- Ăn chay (không thịt, cá) ----------
MEAT_KEYWORDS = [
    "thịt", "gà", "heo", "lợn", "bò", "vịt", "trâu", "dê", "cừu", "ếch", "lươn", "chim", "bồ câu",
    "sườn", "ba chỉ", "ba rọi", "xương", "gan", "chả", "giò", "nem", "xúc xích", "lạp xưởng",
    "xá xíu", "pate", "giăm bông", "dăm bông", "ruốc", "chà bông", "lộn", "mỡ heo",
    "cá", "tôm", "tép", "cua", "ghẹ", "mực", "bạch tuộc", "nghêu", "ngao", "sò", "hến", "ốc", "hàu",
    "hải sản", "surimi", "mắm", "dầu hào", "hạt nêm",
    "meat", "chicken", "beef", "pork", "fish", "shrimp", "bacon", "ham", "seafood", "oyster",
]
# Cụm có chứa từ khóa nhưng vẫn là đồ chay (trứng được tính là ăn chay vì không phải thịt, cá)
MEAT_EXCEPTIONS = [
    "trứng gà", "trứng vịt", "trứng cút", "trứng chim cút", "hột gà", "hột vịt",
    "nấm đùi gà", "nấm mỡ gà", "nấm mào gà", "nấm sò", "đậu gà", "rau càng cua", "cà dái dê",
    "rau diếp cá", "diếp cá", "cá nhân", "ốc quế", "mực nước", "tép tỏi", "tép sả", "tép hành",
    "tép chanh", "tép bưởi", "tép cam", "ruốc nấm", "hạt nêm nấm", "hạt nêm rau củ",
]
_MEAT_WORDS = "|".join(re.escape(w) for w in sorted(MEAT_KEYWORDS, key=len, reverse=True))
# "nước mắm chay", "sườn non chay", "thịt ba chỉ chay": từ khóa theo sau (cách tối đa 2 chữ) là "chay"
_VEGAN_PHRASE = re.compile(rf"(?<!\S)(?:{_MEAT_WORDS})(?:\s+\S+){{0,2}}?\s+chay(?!\S)")


def text_has_meat(text: str) -> bool:
    """Đoạn chữ này có nhắc đến thịt, cá hoặc gia vị làm từ thịt cá không?"""
    text = normalize(text)
    text = re.sub(r"(?<!\S)(\d+|vài|mấy|một|hai|ba) tép(?!\S)", " ", text)  # "2 tép" tỏi
    text = _VEGAN_PHRASE.sub(" ", text)
    for phrase in sorted(MEAT_EXCEPTIONS, key=len, reverse=True):
        text = _remove_phrase(text, phrase)
    return any(_has_phrase(text, keyword) for keyword in MEAT_KEYWORDS)


def find_meat(texts: List[str], table: Dict[str, Food]) -> List[str]:
    """Những mục không phải đồ chay. Kiểm tra cả tên gốc và tên chính trong bảng dinh dưỡng."""
    found = []
    for text in texts:
        food = find_food(text, table)
        # Tên đã ghi "chay" thì tin tên đó, không đổi sang tên trong bảng
        candidates = [text] if "chay" in normalize(text).split() or not food else [text, food.name]
        if any(text_has_meat(c) for c in candidates):
            found.append(text)
    return found


def merge_ingredients(*lists: List[str]) -> List[str]:
    """Gộp nhiều danh sách, bỏ tên lặp lại (giữ thứ tự)."""
    result, seen = [], set()
    for items in lists:
        for item in items or []:
            key = normalize(item)
            if key and key not in seen:
                seen.add(key)
                result.append(item)
    return result


def is_available(ingredient: str, owned: List[str], table: Dict[str, Food], pantry=PANTRY) -> bool:
    """Người dùng đã có nguyên liệu này chưa (hoặc nó là gia vị có sẵn)?"""
    food = find_food(ingredient, table)
    if food and food.name in pantry:
        return True
    name = normalize(ingredient)
    for item in owned:
        item_name = normalize(item)
        item_food = find_food(item, table)
        # "trứng" khớp "trứng gà"; "thịt heo" khớp "thịt heo xay"
        pairs = [(name, item_name)]
        if food and item_food:
            if food.name == item_food.name:
                return True
            if item_food.name == "thịt gà" and food.name in CHICKEN_PARTS:
                return True
            pairs.append((food.name, item_food.name))  # "hột gà" khớp "trứng gà luộc"
        for needed, have in pairs:
            if (needed + " ").startswith(have + " ") or (have + " ").startswith(needed + " "):
                return True
    return False


def to_buy(recipe: Recipe, owned: List[str], table: Dict[str, Food], pantry=PANTRY) -> List[str]:
    return [i.name for i in recipe.ingredients if not is_available(i.name, owned, table, pantry)]


# ---------- Lọc món ----------
def check_recipe(recipe: Recipe, table: Dict[str, Food], max_kcal: float, max_time: int,
                 allergies: List[str], people: int, vegetarian: bool = False) -> dict:
    """Kiểm tra một món. "reasons" rỗng nghĩa là món đạt mọi điều kiện."""
    servings = recipe.servings if recipe.servings > 0 else people
    amounts = [(i.name, max(i.grams, 0)) for i in recipe.ingredients]
    result = nutrition.calculate(amounts, servings, table)

    total_grams = sum(g for _, g in amounts)
    missing_grams = sum(r["grams"] for r in result["rows"] if r["kcal"] is None)
    missing_share = missing_grams / total_grams if total_grams else 1.0

    texts = [recipe.name] + [i.name for i in recipe.ingredients]
    allergens = find_allergens(texts, allergies, table)
    # Kiểm tra cả các bước nấu, phòng khi AI quên ghi gia vị vào danh sách nguyên liệu
    steps = " . ".join(recipe.steps)
    for allergen in allergies:
        if allergen not in allergens and text_has_allergen(steps, allergen):
            allergens[allergen] = ["các bước nấu"]

    reasons = []
    if allergens:
        reasons.append("allergy")
    if vegetarian and (find_meat(texts, table) or text_has_meat(steps)):
        reasons.append("meat")
    if recipe.time_minutes > max_time:
        reasons.append("time")
    if missing_share > MAX_MISSING_SHARE:
        reasons.append("data")
    elif result["per_person"] > max_kcal:
        reasons.append("calories")

    return {
        "recipe": recipe,
        "servings": servings,
        "kcal_per_person": result["per_person"],
        "missing": result["missing"],
        "allergens": allergens,
        "reasons": reasons,
    }


def filter_recipes(recipes: List[Recipe], table: Dict[str, Food], max_kcal: float, max_time: int,
                   allergies: List[str], people: int, owned: List[str], limit: int = 3,
                   max_buy: Optional[int] = None, pantry=PANTRY, vegetarian: bool = False):
    """AI đề xuất 5 món, code chỉ giữ tối đa 3 món đạt điều kiện.

    max_buy: số thứ tối đa người dùng chịu mua thêm (None = không giới hạn).
    Ưu tiên món ít phải mua thêm (tiết kiệm), rồi đến món tính được đủ calo.
    Trả về (danh sách món được chọn, danh sách món bị loại).
    """
    accepted, rejected = [], []
    for recipe in recipes:
        info = check_recipe(recipe, table, max_kcal, max_time, allergies, people, vegetarian)
        info["to_buy"] = to_buy(recipe, owned, table, pantry)
        if max_buy is not None and len(info["to_buy"]) > max_buy:
            info["reasons"].append("buy")
        (rejected if info["reasons"] else accepted).append(info)
    accepted.sort(key=lambda x: (len(x["to_buy"]), len(x["missing"])))
    return accepted[:limit], rejected


# ---------- Góc sinh viên tiết kiệm (không dùng AI) ----------
def suggest_from_book(book: List[BookRecipe], table: Dict[str, Food], owned: List[str], max_kcal: float,
                      max_time: int, allergies: List[str], people: int, pantry=PANTRY,
                      vegetarian: bool = False) -> List[dict]:
    """Tìm trong sổ món những món hợp với đồ đang có.

    - Món phải dùng ít nhất một nguyên liệu chính người dùng có.
    - Nguyên liệu "optional" mà chưa có thì bỏ ra (không bắt mua, không tính calo).
    - Vẫn phải đạt điều kiện calo, thời gian, dị ứng.
    Món phải mua ít nhất đứng trước.
    """
    results = []
    for entry in book:
        used, extras, owned_count = [], [], 0
        for item in entry.ingredients:
            if item.optional and not is_available(item.name, owned, table, pantry):
                extras.append(item.name)
                continue
            used.append(RecipeIngredient(name=item.name, grams=item.grams))
            food = find_food(item.name, table)
            is_seasoning = food is not None and food.name in PANTRY
            if not item.optional and not is_seasoning and is_available(item.name, owned, table, pantry=[]):
                owned_count += 1
        if owned_count == 0:
            continue
        recipe = Recipe(name=entry.name, ingredients=used, steps=entry.steps,
                        time_minutes=entry.time_minutes, servings=entry.servings)
        info = check_recipe(recipe, table, max_kcal, max_time, allergies, people, vegetarian)
        if info["reasons"]:
            continue
        info["to_buy"] = to_buy(recipe, owned, table, pantry)
        info["extras"] = extras
        info["owned_count"] = owned_count
        results.append(info)
    results.sort(key=lambda x: (len(x["to_buy"]), -x["owned_count"], x["recipe"].time_minutes))
    return results


def best_purchases(results: List[dict], top: int = 3):
    """Nếu chỉ mua thêm đúng 1 thứ thì mua gì mở ra được nhiều món nhất?

    Trả về danh sách (tên thứ cần mua, [tên các món nấu thêm được]).
    """
    unlocked: Dict[str, List[str]] = {}
    for info in results:
        if len(info["to_buy"]) == 1:
            unlocked.setdefault(info["to_buy"][0], []).append(info["recipe"].name)
    return sorted(unlocked.items(), key=lambda pair: -len(pair[1]))[:top]
