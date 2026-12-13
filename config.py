"""Cấu hình chung của NutriLens AI.

Muốn đổi model, điền link GitHub hay sửa tên thành viên thì chỉ cần sửa file này.
"""
import os
from pathlib import Path

# Tên model Gemini. Đã kiểm tra trên https://aistudio.google.com/docs/models
# và trang pricing ngày 05/12/2026: cả hai model đều còn dùng được và có gói miễn phí.
MODEL = "gemini-3.5-flash-lite"      # model chính
FALLBACK_MODEL = "gemini-3.6-flash"  # model dự phòng khi model chính lỗi

# Đổi mỗi khi sửa câu lệnh (prompt) trong ai_client.py, để ghi vào kết quả kiểm thử
PROMPT_VERSION = "v3-2026-12-12"

# Tên khóa trong file .streamlit/secrets.toml (KHÔNG ghi khóa thật vào code)
SECRET_NAME = "GEMINI_API_KEY"

MAX_IMAGE_SIZE = 1024         # cạnh dài nhất của ảnh trước khi gửi (pixel)
REQUEST_TIMEOUT_MS = 60_000   # chờ AI tối đa 60 giây

BASE_DIR = Path(__file__).parent
DATA_DIR = BASE_DIR / "data"
NUTRITION_CSV = DATA_DIR / "nutrition.csv"
SAMPLE_MEAL = DATA_DIR / "sample_meal.json"
SAMPLE_RECIPES = DATA_DIR / "sample_recipes.json"
STUDENT_RECIPES = DATA_DIR / "student_recipes.json"  # sổ món rẻ cho sinh viên

# Hồ sơ, nhật ký, tủ lạnh của người dùng (KHÔNG đưa lên GitHub, xem .gitignore)
USER_DATA_DIR = Path(os.environ.get("NUTRILENS_DATA_DIR") or BASE_DIR / "user_data")

# Link repo GitHub của nhóm (hiện ở nút GitHub trên thanh bên)
GITHUB_URL = "https://github.com/ttthuong095-beep/nutrilens-ai"

TEAM = [
    ("Phạm Trần Thanh Ngọc", "nhóm trưởng"),
    ("Trần Thị Thương", "sản phẩm, slide"),
    ("Phạm Mỹ Vy", "AI, prompt"),
    ("Hà Ngân Châu", "dữ liệu, đánh giá"),
    ("Nguyễn Thị Minh Thư", "giao diện, triển khai"),
]
