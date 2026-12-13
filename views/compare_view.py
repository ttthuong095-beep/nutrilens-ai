"""So sánh dinh dưỡng, nguyên liệu, đường, muối của 2 hay nhiều thứ."""
import pandas as pd
import streamlit as st

import ai_client
import nutrition

# (khóa, tên hàng, đơn vị, "thấp" hay "cao" thì đáng chọn hơn; None = không xếp hạng)
CRITERIA = [
    ("kcal", "Năng lượng", "kcal", "thấp"), ("protein", "Đạm", "g", "cao"), ("carb", "Tinh bột", "g", None),
    ("fat", "Chất béo", "g", "thấp"), ("fiber", "Chất xơ", "g", "cao"), ("sugar", "Đường", "g", "thấp"),
    ("sodium", "Natri", "mg", "thấp"), ("salt", "Quy ra muối", "g", "thấp"),
]


def _with_salt(values: dict) -> dict:
    sodium = values.get("sodium")
    return {**values, "salt": None if sodium is None else sodium * 2.5 / 1000}  # muối ≈ natri × 2,5


def food_item(name: str, grams: float, table: dict) -> dict:
    food = nutrition.find_food(name, table)
    return {"name": name, "basis": f"{grams:g} g", "values": _with_salt(nutrition.portion(name, grams, table)),
            "ingredients": name, "source": food.source if food else "", "missing": []}


def dish_item(recipe, table: dict) -> dict:
    used = [(i.name, i.grams / recipe.servings) for i in recipe.ingredients if not i.optional]
    totals, missing = nutrition.total_portions(used, table)
    return {"name": recipe.name, "basis": "1 phần", "values": _with_salt(totals),
            "ingredients": ", ".join(f"{n} {g:.0f} g" for n, g in used),
            "source": "Tính từ bảng dinh dưỡng theo sổ món", "missing": missing}


def label_item(label: dict) -> dict:
    keys = {"kcal": "kcal", "protein": "protein_g", "carb": "carb_g", "fat": "fat_g", "fiber": "fiber_g",
            "sugar": "sugar_g", "sodium": "sodium_mg"}
    values = {key: None if label[column] < 0 else label[column] for key, column in keys.items()}
    return {"name": "📦 " + label["name"], "basis": "100 g", "values": _with_salt(values),
            "ingredients": ", ".join(label["ingredients"]) or "không đọc được",
            "source": "AI đọc từ nhãn bạn chụp", "missing": []}


def verdicts(items: list) -> list:
    """Ví dụ "Ít đường nhất: sữa tươi". Chỉ so những thứ có số liệu."""
    lines = []
    for key, label, unit, better in CRITERIA[:-1]:
        known = [(item["values"][key], item["name"]) for item in items if item["values"].get(key) is not None]
        if better is None or len(known) < 2:
            continue
        best = min(known) if better == "thấp" else max(known)
        if len({value for value, _ in known}) == 1:
            continue
        word = "Ít" if better == "thấp" else "Nhiều"
        lines.append(f"{word} {label.lower()} nhất: **{best[1]}** ({best[0]:.1f} {unit})")
    return lines


def render_label_reader(api_key: str):
    st.caption("Chụp bảng dinh dưỡng và phần thành phần trên bao bì. AI có thể đọc sai, hãy đối chiếu lại.")
    photo = st.file_uploader("Ảnh nhãn sản phẩm", type=["jpg", "jpeg", "png", "webp"], key="label_file")
    a, b = st.columns(2)
    if a.button("Đọc nhãn và thêm vào so sánh", icon="🔍", key="label_btn", width="stretch"):
        if photo is None:
            st.warning("Chưa có ảnh.", icon="🖼️")
        elif not api_key:
            st.info("Cần khóa Gemini API để đọc nhãn.", icon="🔑")
        else:
            try:
                with st.spinner("Đang đọc nhãn…"):
                    label, _ = ai_client.read_label(ai_client.create_client(api_key), photo.getvalue())
                if label.is_label:
                    st.session_state.setdefault("labels", []).append(label.model_dump())
                else:
                    st.warning("Ảnh này không giống nhãn thực phẩm.", icon="🤔")
            except ai_client.AIError:
                st.error("AI chưa đọc được nhãn. Đợi một chút rồi bấm lại.", icon="📡")
    if st.session_state.get("labels"):
        b.button("Bỏ các nhãn đã đọc", key="label_clear", width="stretch",
                 on_click=lambda: st.session_state.pop("labels", None))


def render(table: dict, book: list, api_key: str):
    st.subheader("⚖️ Đang phân vân? Đặt cạnh nhau mà so", anchor=False)
    foods = st.multiselect("Thực phẩm trong bảng", nutrition.food_names(table), key="cmp_foods",
                           placeholder="Ví dụ: sữa tươi, sữa đặc")
    grams = st.number_input("So theo bao nhiêu gram mỗi loại?", 10, 1000, value=100, step=10, key="cmp_grams")
    dishes = st.multiselect("Món ăn (tính cho 1 phần)", [r.name for r in book], key="cmp_dishes",
                            placeholder="Ví dụ: Cơm chiên trứng, Mì gói trứng rau")
    with st.expander("📦 So sánh đồ đóng gói bằng ảnh nhãn"):
        render_label_reader(api_key)

    items = [food_item(name, grams, table) for name in foods]
    items += [dish_item(r, table) for r in book if r.name in dishes]
    for label in st.session_state.get("labels", []):
        item = label_item(label)
        while item["name"] in [i["name"] for i in items]:
            item["name"] += " (2)"
        items.append(item)
    if len(items) < 2:
        st.info("Chọn từ 2 thứ trở lên để so sánh.", icon="👆")
        return

    if len({item["basis"] for item in items}) > 1:
        st.warning("Các cột đang tính theo khẩu phần khác nhau (xem hàng đầu).", icon="📏")
    columns = {}
    for item in items:
        cells = [item["basis"]]
        cells += ["—" if item["values"].get(key) is None else f"{item['values'][key]:.1f} {unit}"
                  for key, _, unit, _ in CRITERIA]
        columns[item["name"]] = cells
    st.dataframe(pd.DataFrame(columns, index=["Khẩu phần"] + [label for _, label, _, _ in CRITERIA]),
                 width="stretch")
    lines = verdicts(items)
    if lines:
        st.markdown("\n".join(f"- {line}" for line in lines))
    missing = sorted({name for item in items for name in item["missing"]})
    if missing:
        st.caption(f"Chưa có số liệu cho: {', '.join(missing)}, nên món liên quan bị tính thiếu.")

    key = st.selectbox("Biểu đồ theo", [c[0] for c in CRITERIA], key="cmp_chart",
                       format_func=lambda k: next(f"{label} ({unit})" for c, label, unit, _ in CRITERIA if c == k))
    st.bar_chart(pd.DataFrame({"Giá trị": [item["values"].get(key) or 0 for item in items]},
                              index=[item["name"] for item in items]), horizontal=True)
    with st.expander("🥬 Nguyên liệu và nguồn số liệu", expanded=True):
        for item in items:
            st.markdown(f"**{item['name']}**: {item['ingredients']}")
            st.caption(item["source"])
