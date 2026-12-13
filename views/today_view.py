"""Tab "Hôm nay": chuỗi ngày, ghi bữa ăn, tổng dinh dưỡng và chênh lệch."""
import streamlit as st

import nutrition
import session
import tracker

FROM_TABLE = "Thực phẩm trong bảng"
FROM_BOOK = "Món trong sổ món"
FROM_PACK = "Tự nhập theo bao bì"
FLAGS = {"goal": "🎯", "limit": "🚧", "around": "⚖️"}


def add_entry(entry: dict):
    session.user()["diary"].append(entry)
    session.persist()
    st.toast(f"Đã ghi: {entry['name']}", icon="📒")


def _when():
    """Ngày và giờ đang chọn trên biểu mẫu (bỏ trống giờ = bây giờ)."""
    time = st.session_state.get("log_time") or tracker.now().time()
    return st.session_state["log_day"], time.strftime("%H:%M"), st.session_state["log_meal"]


def _add_from_table(table: dict):
    name, grams = st.session_state.get("log_food"), st.session_state.get("log_grams")
    if not name or not grams:
        st.session_state["log_error"] = "Chọn thực phẩm và nhập số gram."
        return
    day, time, meal = _when()
    values = nutrition.portion(name, grams, table)
    add_entry(tracker.make_entry(name, grams, meal, day, time, values,
                                 [name] if values["kcal"] is None else []))


def _add_from_book(book: list, table: dict):
    name, servings = st.session_state.get("log_dish"), st.session_state.get("log_servings")
    recipe = next((r for r in book if r.name == name), None)
    if recipe is None or not servings:
        st.session_state["log_error"] = "Chọn món và số phần."
        return
    share = servings / recipe.servings
    used = [(i.name, i.grams * share) for i in recipe.ingredients if not i.optional]
    totals, missing = nutrition.total_portions(used, table)
    day, time, meal = _when()
    add_entry(tracker.make_entry(name, sum(g for _, g in used), meal, day, time, totals, missing))


def _add_from_pack():
    name = st.session_state.get("pack_name", "").strip()
    kcal = st.session_state.get("pack_kcal")
    if not name or kcal is None:
        st.session_state["log_error"] = "Nhập ít nhất tên và số kcal."
        return
    values = {key: st.session_state.get(f"pack_{key}") for key, *_ in tracker.NUTRIENTS}
    day, time, meal = _when()
    add_entry(tracker.make_entry(name, st.session_state.get("pack_grams") or 0, meal, day, time, values))


def render_add_form(table: dict, book: list):
    st.markdown("#### ➕ Ghi một món đã ăn")
    source = st.radio("Lấy từ đâu?", [FROM_TABLE, FROM_BOOK, FROM_PACK], horizontal=True, key="log_source")
    st.session_state.setdefault("log_day", tracker.today())
    st.session_state.setdefault("log_meal", tracker.default_meal(tracker.now().hour))
    a, b, c = st.columns(3)
    a.selectbox("Bữa", tracker.MEALS, key="log_meal")
    b.date_input("Ngày ăn", key="log_day", max_value=tracker.today(), format="DD/MM/YYYY")
    c.time_input("Giờ ăn (bỏ trống = bây giờ)", value=None, key="log_time")

    if source == FROM_TABLE:
        a, b = st.columns([2, 1])
        a.selectbox("Thực phẩm", nutrition.food_names(table), index=None, key="log_food",
                    placeholder="Gõ để tìm: cơm, trứng…")
        b.number_input("Khẩu phần (gram)", 1, 3000, value=100, step=10, key="log_grams")
        st.button("Ghi vào nhật ký", type="primary", icon="📒", key="add_food_btn",
                  on_click=_add_from_table, args=(table,), width="stretch")
    elif source == FROM_BOOK:
        a, b = st.columns([2, 1])
        a.selectbox("Món", [r.name for r in book], index=None, key="log_dish", placeholder="Chọn món")
        b.number_input("Số phần đã ăn", 0.5, 5.0, value=1.0, step=0.5, key="log_servings")
        st.button("Ghi vào nhật ký", type="primary", icon="📒", key="add_dish_btn",
                  on_click=_add_from_book, args=(book, table), width="stretch")
    else:
        st.caption("Nhập số của đúng phần bạn đã ăn (xem nhãn trên bao bì). Ô nào không biết thì bỏ trống.")
        a, b, c = st.columns([2, 1, 1])
        a.text_input("Tên món", key="pack_name")
        b.number_input("Gram", 0, 3000, value=None, key="pack_grams")
        c.number_input("Năng lượng (kcal)", 0.0, 5000.0, value=None, key="pack_kcal")
        columns = st.columns(3)
        for index, (key, label, unit, _) in enumerate(tracker.NUTRIENTS[1:]):
            columns[index % 3].number_input(f"{label} ({unit})", 0.0, 100000.0, value=None, key=f"pack_{key}")
        st.button("Ghi vào nhật ký", type="primary", icon="📒", key="add_pack_btn",
                  on_click=_add_from_pack, width="stretch")
    if st.session_state.get("log_error"):
        st.warning(st.session_state.pop("log_error"), icon="✏️")


def render_totals(entries: list, target: dict):
    eaten = tracker.totals(entries)
    if target is None:
        a, b, c, d = st.columns(4)
        a.metric("Đã ăn", f"{eaten['kcal']:.0f} kcal")
        b.metric("Đạm", f"{eaten['protein']:.0f} g")
        c.metric("Tinh bột", f"{eaten['carb']:.0f} g")
        d.metric("Béo", f"{eaten['fat']:.0f} g")
    else:
        for row in tracker.compare(eaten, target):
            st.progress(
                min(row["ratio"], 1.0),
                text=f"{FLAGS[row['kind']]} **{row['label']}**: {row['eaten']:.0f} / {row['target']:.0f} "
                     f"{row['unit']} · {row['note']}")
        st.caption("🎯 nên đạt · 🚧 không nên vượt · ⚖️ nên gần mức. Đường là đường tổng (gồm cả đường tự nhiên "
                   "trong trái cây, sữa), còn giới hạn của WHO tính cho đường thêm vào.")
    missing = tracker.missing_names(entries)
    if missing:
        st.warning(f"**Chưa có số liệu cho: {', '.join(missing)}.** Tổng thực tế cao hơn.", icon="📋")


def _water(amount: int):
    water = session.user()["water"]
    day = st.session_state["log_day"].isoformat()
    water[day] = max(water.get(day, 0) + amount, 0)
    session.persist()


def render_water(day, target: dict):
    drunk = session.user()["water"].get(day.isoformat(), 0)
    goal = target["water"] if target else 1600
    st.progress(min(drunk / goal, 1.0), text=f"💧 **Nước uống**: {drunk} / {goal} ml")
    a, b, c = st.columns(3)
    a.button("Uống 250 ml", key="water_250", on_click=_water, args=(250,), width="stretch")
    b.button("Uống 500 ml", key="water_500", on_click=_water, args=(500,), width="stretch")
    c.button("Bớt 250 ml", key="water_minus", on_click=_water, args=(-250,), width="stretch")


def _delete(entry_id: str):
    data = session.user()
    data["diary"] = [e for e in data["diary"] if e["id"] != entry_id]
    session.persist()


def render_entries(entries: list):
    if not entries:
        st.caption("Ngày này chưa ghi món nào.")
        return
    for entry in sorted(entries, key=lambda e: e["time"]):
        left, right = st.columns([6, 1])
        kcal = "chưa có số" if entry.get("kcal") is None else f"{entry['kcal']:.0f} kcal"
        grams = f" · {entry['grams']:.0f} g" if entry["grams"] else ""
        left.markdown(f"**{entry['time']}** · {entry['meal']} — {entry['name']}{grams} · {kcal}")
        right.button("🗑️", key=f"del_{entry['id']}", on_click=_delete, args=(entry["id"],), help="Xóa dòng này")


def _make_profile():
    st.session_state["skip_profile"] = False


def render(table: dict, book: list):
    diary = session.user()["diary"]
    today = tracker.today()
    if st.session_state.get("just_saved") and session.target():
        t = session.target()
        st.success(
            f"**Đã lưu hồ sơ.** Mức tham khảo của bạn: {t['kcal']:.0f} kcal, đạm {t['protein']:.0f} g, "
            f"tinh bột {t['carb']:.0f} g, béo {t['fat']:.0f} g, xơ {t['fiber']:.0f} g, nước uống "
            f"{t['water'] / 1000:g} L mỗi ngày. Lời khuyên của huấn luyện viên ở tab **👤 Hồ sơ**.",
            icon="✅")
    day_now, day_best = tracker.daily_streak(diary, today)
    week_now, week_best, week_days = tracker.weekly_streak(diary, today)
    a, b, c = st.columns(3)
    a.metric("🔥 Daily Streak", f"{day_now} ngày", help=f"Số ngày ghi liên tiếp. Kỷ lục: {day_best} ngày.",
             border=True)
    b.metric("📅 Weekly Streak", f"{week_now} tuần",
             help=f"Số tuần liên tiếp ghi đủ {tracker.WEEK_NEEDS_DAYS} ngày. Kỷ lục: {week_best} tuần.",
             border=True)
    c.metric(f"🗓️ Tuần này (cần {tracker.WEEK_NEEDS_DAYS} ngày)", f"{week_days} ngày", border=True)

    target = session.target()
    if target is None:
        st.info("Chưa có hồ sơ nên chưa so được với mức tham khảo.", icon="👤")
        st.button("Tạo hồ sơ", icon="✨", key="make_profile_btn", on_click=_make_profile)

    st.session_state.setdefault("log_day", today)
    day = st.session_state["log_day"]
    st.markdown(f"#### 📊 Ngày {day:%d/%m/%Y}")
    entries = tracker.between(diary, day, day)
    summary = st.container()
    with summary:
        render_totals(entries, target)
        render_water(day, target)
        render_entries(entries)
    render_add_form(table, book)
