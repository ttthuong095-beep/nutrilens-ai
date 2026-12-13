"""Tủ lạnh đã lưu: xem, sửa, chụp ảnh để thêm, nhắc hạn dùng, trừ nguyên liệu sau khi nấu."""
from datetime import date, timedelta

import pandas as pd
import streamlit as st

import ai_client
import inventory
import nutrition
import session
import tracker

COLUMNS = ["Tên", "Gram", "Hạn dùng"]


def _config():
    return {
        "Tên": st.column_config.TextColumn("Tên", required=True),
        "Gram": st.column_config.NumberColumn("Gram", min_value=0, step=10, format="%d"),
        "Hạn dùng": st.column_config.DateColumn("Hạn dùng", format="DD/MM/YYYY"),
    }


def _frame(rows: list) -> pd.DataFrame:
    frame = pd.DataFrame(rows, columns=COLUMNS)
    frame["Gram"] = frame["Gram"].astype(float)
    return frame


def _items(frame: pd.DataFrame) -> list:
    """Đổi bảng người dùng đã sửa thành danh sách đồ. Bỏ dòng trống hoặc 0 gram."""
    items = []
    for row in frame.to_dict("records"):
        name, grams, expiry = row.get("Tên"), row.get("Gram"), row.get("Hạn dùng")
        if not isinstance(name, str) or not name.strip() or pd.isna(grams) or grams <= 0:
            continue
        if pd.isna(expiry):
            expiry = None
        elif not isinstance(expiry, str):
            expiry = expiry.strftime("%Y-%m-%d")
        items.append(inventory.new_item(name, grams, expiry[:10] if expiry else None, tracker.today()))
    return items


def _save(items: list, message: str):
    session.user()["fridge"] = items
    session.persist()
    st.session_state["fridge_rev"] = st.session_state.get("fridge_rev", 0) + 1
    st.session_state.pop("groceries", None)
    st.toast(message, icon="🧊")
    st.rerun()


def render_alerts(fridge: list):
    today = tracker.today()
    old = inventory.expired(fridge, today)
    if old:
        st.error("**Đã quá hạn, kiểm tra rồi bỏ:** " + ", ".join(i["name"] for i in old), icon="🚮")
    soon = inventory.expiring(fridge, today)
    if soon:
        parts = [f"{i['name']} ({'hôm nay' if inventory.days_left(i, today) == 0 else f'còn {inventory.days_left(i, today)} ngày'})"
                 for i in soon]
        st.warning("**Sắp hết hạn, nên nấu trước:** " + ", ".join(parts), icon="⏰")


def render_scan(table: dict, api_key: str):
    """Chụp đồ mới mua hoặc cả tủ lạnh, AI liệt kê, người dùng kiểm tra rồi mới lưu."""
    mode = st.radio("Đưa ảnh bằng cách nào?", ["Tải ảnh lên", "Chụp bằng camera"], horizontal=True,
                    key="scan_mode")
    if mode == "Tải ảnh lên":
        photo = st.file_uploader("Ảnh tủ lạnh hoặc đồ mới mua", type=["jpg", "jpeg", "png", "webp"],
                                 key="scan_file")
    else:
        photo = st.camera_input("Chụp đồ", key="scan_camera")
    if st.button("Nhận diện đồ trong ảnh", icon="🔍", key="scan_btn", width="stretch"):
        if photo is None:
            st.warning("Chưa có ảnh.", icon="🖼️")
        elif not api_key:
            st.info("Cần khóa Gemini API để nhận diện ảnh. Bạn vẫn thêm tay được vào bảng phía trên.", icon="🔑")
        else:
            try:
                with st.spinner("Đang xem trong ảnh có gì…"):
                    found, _ = ai_client.detect_groceries(
                        ai_client.create_client(api_key), photo.getvalue(), nutrition.food_names(table))
                st.session_state["groceries"] = [
                    {"Tên": item.name, "Gram": item.grams,
                     "Hạn dùng": tracker.today() + timedelta(days=min(max(item.shelf_days, 0), 365))}
                    for item in found.items]
                if not found.items:
                    st.warning("Không thấy thực phẩm trong ảnh. Thử chụp gần và đủ sáng hơn.", icon="🤔")
            except ai_client.AIError:
                st.error("AI chưa đọc được ảnh này. Đợi một chút rồi bấm lại.", icon="📡")

    found = st.session_state.get("groceries")
    if found:
        st.markdown("**Kiểm tra trước khi lưu.** Gram và hạn dùng là AI ước tính, hãy xem bao bì và sửa lại.")
        edited = st.data_editor(_frame(found), column_config=_config(), num_rows="dynamic",
                                hide_index=True, width="stretch", key="scan_editor")
        a, b = st.columns(2)
        fridge = session.user()["fridge"]
        if a.button("Thêm vào tủ lạnh", type="primary", icon="➕", key="scan_add", width="stretch"):
            _save(inventory.add_items(fridge, _items(edited), table), "Đã thêm vào tủ lạnh")
        if b.button("Thay toàn bộ (ảnh chụp cả tủ)", icon="🔁", key="scan_replace", width="stretch"):
            _save(_items(edited), "Đã cập nhật tủ lạnh")


def render(table: dict, api_key: str):
    fridge = session.user()["fridge"]
    today = tracker.today()
    with st.container(border=True):
        st.markdown(f"**🧊 Đồ đang cất trong tủ lạnh: {len(fridge)} món** (được lưu cho lần sau)")
        render_alerts(fridge)
        with st.expander("📋 Xem và sửa danh sách", expanded=False):
            st.caption("Bấm ô để sửa, thêm dòng mới ở cuối bảng, chọn dòng rồi bấm thùng rác để xóa.")
            rows = [{"Tên": i["name"], "Gram": i["grams"],
                     "Hạn dùng": date.fromisoformat(i["expiry"]) if i["expiry"] else None}
                    for i in sorted(fridge, key=lambda i: i["expiry"] or "9999")]
            edited = st.data_editor(
                _frame(rows), column_config=_config(), num_rows="dynamic", hide_index=True, width="stretch",
                key=f"fridge_editor_{st.session_state.get('fridge_rev', 0)}")
            if st.button("Lưu thay đổi", icon="💾", key="fridge_save"):
                _save(_items(edited), "Đã lưu tủ lạnh")
        with st.expander("📸 Chụp đồ mới mua hoặc chụp cả tủ để thêm nhanh"):
            render_scan(table, api_key)
        if fridge:
            st.checkbox("Dùng đồ trong tủ lạnh này để gợi ý món", value=True, key="use_fridge")
    if not st.session_state.get("use_fridge", True):
        return []
    return inventory.usable(fridge, today)


def deduction_panel(used: list, table: dict, key: str) -> bool:
    """Hiện những thứ sẽ trừ khỏi tủ lạnh; người dùng sửa số rồi xác nhận. Trả về True khi đã trừ."""
    fridge = session.user()["fridge"]
    plan = inventory.plan_deduction(fridge, used, tracker.today(), table)
    if not plan:
        st.caption("Trong tủ lạnh không có nguyên liệu nào khớp với món này.")
        return False
    frame = pd.DataFrame([{"Nguyên liệu": p["name"], "Đang có (g)": p["have"], "Trừ (g)": p["deduct"]}
                          for p in plan])
    edited = st.data_editor(frame, hide_index=True, width="stretch", disabled=["Nguyên liệu", "Đang có (g)"],
                            key=f"{key}_editor")
    st.caption("Số trừ lấy theo món đã nấu (đồ chín được quy ra đồ sống). Sửa nếu bạn dùng nhiều hay ít hơn.")
    if st.button("Xác nhận trừ khỏi tủ lạnh", type="primary", icon="✅", key=f"{key}_confirm"):
        for row, amount in zip(plan, edited["Trừ (g)"]):
            row["deduct"] = 0 if pd.isna(amount) else amount
        session.user()["fridge"] = inventory.apply_deduction(fridge, plan)
        session.persist()
        st.session_state["fridge_rev"] = st.session_state.get("fridge_rev", 0) + 1
        st.toast("Đã trừ nguyên liệu trong tủ lạnh", icon="🧊")
        return True
    return False


@st.dialog("🍳 Đã nấu món này")
def cooked_dialog(name: str, used: list, table: dict):
    st.markdown(f"**{name}**")
    if deduction_panel(used, table, "cooked"):
        st.rerun()
