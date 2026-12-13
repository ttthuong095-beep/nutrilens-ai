"""Lưu hồ sơ, nhật ký ăn, tủ lạnh của từng người vào một file JSON trong thư mục user_data/.

Không có đăng nhập. Mỗi người có một "mã hồ sơ" ngẫu nhiên nằm trên địa chỉ trang (?ho_so=...),
ai có mã thì xem được dữ liệu, nên mã phải dài và khó đoán.
"""
import json
import os
import re
import secrets
from pathlib import Path

import config

# Mã chỉ gồm chữ, số, _ và -. Kiểm tra chặt để không ai dùng mã kiểu "../.." đọc file khác.
_CODE = re.compile(r"[A-Za-z0-9_-]{12,40}")


def new_code() -> str:
    return secrets.token_urlsafe(12)  # 16 ký tự ngẫu nhiên


def valid_code(code) -> bool:
    return bool(code) and _CODE.fullmatch(str(code)) is not None


def empty() -> dict:
    return {"version": 1, "profile": None, "diary": [], "water": {}, "weights": [], "fridge": []}


def _path(code: str) -> Path:
    if not valid_code(code):
        raise ValueError("Mã hồ sơ không hợp lệ")
    return Path(config.USER_DATA_DIR) / f"{code}.json"


def load(code: str):
    """Đọc dữ liệu của mã này. Chưa có file (hoặc file hỏng) thì trả về None."""
    try:
        return parse(_path(code).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def save(code: str, data: dict):
    """Ghi ra file tạm rồi đổi tên, để mất điện giữa chừng không làm hỏng file cũ."""
    path = _path(code)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(".tmp")
    temp.write_text(dump(data), encoding="utf-8")
    os.replace(temp, path)


def delete(code: str):
    try:
        _path(code).unlink()
    except OSError:
        pass


def dump(data: dict) -> str:
    return json.dumps(data, ensure_ascii=False, indent=2)


def parse(text: str) -> dict:
    """Đọc nội dung JSON (kể cả file sao lưu người dùng tải lên). Sai cấu trúc thì báo ValueError."""
    data = json.loads(text)
    if not isinstance(data, dict) or data.get("version") != 1:
        raise ValueError("Đây không phải file sao lưu của NutriLens")
    result = empty()
    for key, default in result.items():
        value = data.get(key, default)
        if key == "profile":
            if value is not None and not isinstance(value, dict):
                raise ValueError("Hồ sơ trong file không đúng cấu trúc")
        elif not isinstance(value, type(default)):
            raise ValueError(f"Mục '{key}' trong file không đúng cấu trúc")
        result[key] = value
    return result
