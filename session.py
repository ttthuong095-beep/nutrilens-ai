"""Dữ liệu của người đang dùng trong phiên hiện tại (đọc, ghi, áp hồ sơ vào thanh bên)."""
import streamlit as st

import storage
import targets

QUERY = "ho_so"  # tên tham số trên địa chỉ trang


def load_user() -> dict:
    """Lấy dữ liệu người dùng: từ phiên đang mở, hoặc từ file theo mã trên địa chỉ trang."""
    code = st.query_params.get(QUERY)
    if "user" not in st.session_state:
        data = storage.load(code) if storage.valid_code(code) else None
        st.session_state["user"] = data or storage.empty()
        st.session_state["code"] = code if data else None
        st.session_state["code_not_found"] = bool(code) and data is None
        apply_to_sidebar()
    return st.session_state["user"]


def user() -> dict:
    return st.session_state["user"]


def persist():
    """Ghi dữ liệu xuống file. Lần ghi đầu tiên thì tạo mã hồ sơ và gắn lên địa chỉ trang."""
    if not st.session_state.get("code"):
        st.session_state["code"] = storage.new_code()
    st.query_params[QUERY] = st.session_state["code"]
    try:
        storage.save(st.session_state["code"], user())
    except OSError:
        st.toast("Không ghi được dữ liệu vào máy chủ. Hãy tải bản sao lưu ở tab Hồ sơ.", icon="⚠️")


def switch_user(data: dict, code: str = None):
    """Đổi sang dữ liệu khác (mở mã cũ, khôi phục sao lưu, hoặc xóa hết)."""
    st.session_state["user"] = data
    st.session_state["code"] = code
    st.session_state["code_not_found"] = False
    st.session_state["fridge_rev"] = st.session_state.get("fridge_rev", 0) + 1
    for key in ("chat", "groceries", "deducted_meal", "ai_report"):
        st.session_state.pop(key, None)
    if code:
        st.query_params[QUERY] = code
    else:
        st.query_params.pop(QUERY, None)
    apply_to_sidebar()


def open_code(code: str) -> bool:
    data = storage.load(code.strip()) if storage.valid_code(code.strip()) else None
    if data is None:
        return False
    switch_user(data, code.strip())
    return True


def target():
    """Mức tham khảo theo hồ sơ; chưa có hồ sơ thì trả về None."""
    profile = user().get("profile")
    return targets.compute(profile) if profile else None


def apply_to_sidebar():
    """Lấy hồ sơ làm giá trị ban đầu cho thanh bên. Chỉ gọi trước khi vẽ các ô nhập hoặc trong callback."""
    profile = st.session_state.get("user", {}).get("profile")
    if not profile:
        return
    per_meal = targets.compute(profile)["kcal_per_meal"]
    st.session_state["max_kcal"] = int(min(max(round(per_meal / 50) * 50, 200), 1200))
    st.session_state["allergies"] = list(profile.get("allergies", []))
    st.session_state["vegetarian"] = profile.get("diet") == "vegetarian"
