"""Cấu trúc dữ liệu mà AI phải trả về (structured output).

Gemini được yêu cầu trả JSON đúng các lớp Pydantic dưới đây.
Chú ý: AI chỉ trả tên món, nguyên liệu và số gram. KHÔNG có trường calo,
vì calo do code Python tính từ bảng data/nutrition.csv.
"""
from typing import List

from pydantic import BaseModel, Field


# ---------- Tab "Chụp món ăn" ----------
class DetectedIngredient(BaseModel):
    name: str = Field(description="Tên nguyên liệu bằng tiếng Việt, viết thường")
    grams_min: float = Field(description="Khối lượng ước tính thấp nhất (gram)")
    grams_max: float = Field(description="Khối lượng ước tính cao nhất (gram)")
    visible: bool = Field(description="true nếu nhìn thấy rõ trong ảnh, false nếu chỉ đoán")


class MealAnalysis(BaseModel):
    is_food: bool = Field(description="true nếu ảnh là món ăn hoặc thực phẩm")
    image_clear: bool = Field(description="false nếu ảnh tối, mờ hoặc nhòe nên khó nhìn rõ")
    dish_name: str = Field(description="Tên món bằng tiếng Việt, để trống nếu không phải món ăn")
    ingredients: List[DetectedIngredient]


# ---------- Tab "Tủ lạnh của tôi" ----------
class RecipeIngredient(BaseModel):
    name: str = Field(description="Tên nguyên liệu bằng tiếng Việt, viết thường")
    grams: float = Field(description="Khối lượng (gram) cho toàn bộ số khẩu phần")


class Recipe(BaseModel):
    name: str = Field(description="Tên món bằng tiếng Việt")
    ingredients: List[RecipeIngredient]
    steps: List[str] = Field(description="Các bước nấu, mỗi bước một câu ngắn")
    time_minutes: int = Field(description="Tổng thời gian chuẩn bị và nấu (phút)")
    servings: int = Field(description="Số người ăn mà khối lượng ở trên đủ cho")


class RecipeList(BaseModel):
    recipes: List[Recipe]
    not_food: List[str] = Field(description="Những mục người dùng nhập mà không phải thực phẩm")
    assumptions: List[str] = Field(description="Giả định đã dùng khi người dùng thiếu số lượng hoặc đơn vị")


# ---------- Chụp đồ mới mua / chụp tủ lạnh ----------
class GroceryItem(BaseModel):
    name: str = Field(description="Tên thực phẩm bằng tiếng Việt, viết thường")
    grams: float = Field(description="Khối lượng ước tính đang có (gram)")
    shelf_days: int = Field(description="Ước tính còn để được bao nhiêu ngày trong tủ lạnh")


class GroceryList(BaseModel):
    is_food: bool = Field(description="false nếu ảnh không có thực phẩm")
    items: List[GroceryItem]


# ---------- Chụp nhãn thực phẩm đóng gói để so sánh ----------
class LabelInfo(BaseModel):
    is_label: bool = Field(description="false nếu ảnh không phải nhãn thực phẩm")
    name: str = Field(description="Tên sản phẩm")
    kcal: float = Field(description="kcal trên 100 g hoặc 100 ml; -1 nếu nhãn không ghi")
    protein_g: float = Field(description="Đạm trên 100 g; -1 nếu không ghi")
    fat_g: float = Field(description="Béo trên 100 g; -1 nếu không ghi")
    carb_g: float = Field(description="Tinh bột trên 100 g; -1 nếu không ghi")
    fiber_g: float = Field(description="Xơ trên 100 g; -1 nếu không ghi")
    sugar_g: float = Field(description="Đường trên 100 g; -1 nếu không ghi")
    sodium_mg: float = Field(description="Natri (mg) trên 100 g; -1 nếu không ghi")
    ingredients: List[str] = Field(description="Thành phần ghi trên bao bì; [] nếu không thấy")


# ---------- Sổ món sinh viên (data/student_recipes.json, không qua AI) ----------
class BookIngredient(RecipeIngredient):
    optional: bool = False  # True = có thì ngon hơn, không có vẫn nấu được


class BookRecipe(Recipe):
    ingredients: List[BookIngredient]


class RecipeBook(BaseModel):
    recipes: List[BookRecipe]
