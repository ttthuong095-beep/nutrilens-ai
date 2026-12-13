"""Giao diện web NutriLens AI.

Chạy:  streamlit run app.py

File này chỉ lo giao diện. Việc gọi AI nằm ở ai_client.py,
tính calo ở nutrition.py, lọc điều kiện ở rules.py.
"""
import json
import math

import streamlit as st

import ai_client
import config
import inventory
import nutrition
import rules
import session
import tracker
from views import chat_view, compare_view, fridge_view, profile_view, report_view, today_view
from schemas import MealAnalysis, RecipeBook, RecipeList

UPLOAD = "📁 Tải ảnh lên"
CAMERA = "📸 Chụp bằng camera"
TIME_OPTIONS = [15, 30, 45, 60, 90]
BUY_OPTIONS = {0: "Không mua gì", 1: "Tối đa 1 thứ", 2: "Tối đa 2 thứ"}
CARDS_PER_ROW = 3
QUICK_PICKS = [
    "trứng", "mì gói", "cơm", "bánh mì", "đậu hũ", "cà chua", "rau muống", "bắp cải",
    "dưa leo", "cà rốt", "khoai tây", "hành tây", "nấm rơm", "thịt heo", "thịt bò", "ức gà",
    "tôm", "cá basa",
]
STEPS = [
    ("👤", "1. Tạo hồ sơ",
     "Trả lời vài câu để có mức calo, đạm, nước của riêng bạn."),
    ("📒", "2. Ghi bữa ăn",
     "Chụp món hoặc chọn thực phẩm. Cất đồ vào tủ lạnh của bạn."),
    ("📊", "3. Theo dõi và được gợi ý",
     "Xem còn thiếu gì, giữ chuỗi ngày, nấu đồ sắp hết hạn."),
]

CSS = """
<style>
.block-container {max-width: 1060px; padding-top: 3rem;}
.hero {background: linear-gradient(135deg, #1B5E20 0%, #43A047 100%); color: #fff;
       border-radius: 18px; padding: 1.3rem 1.5rem;}
.hero .title {font-size: 2.1rem; font-weight: 800; line-height: 1.25;}
.hero .slogan {font-size: 1.1rem; margin-top: .3rem;}
.steps {display: grid; grid-template-columns: repeat(3, 1fr); gap: .75rem; margin-bottom: .5rem;}
.step {display: flex; gap: .7rem; align-items: flex-start; font-size: .92rem; line-height: 1.45;
       border: 1px solid #CFE3CF; background: #F7FBF7; border-radius: 12px; padding: .75rem .85rem;}
.step .icon {font-size: 1.9rem; line-height: 1.2;}
.empty {text-align: center; padding: .6rem 0;}
.empty .icon {font-size: 3.4rem; line-height: 1.25;}
[data-testid="stColumn"] h3 {font-size: 1.2rem; line-height: 1.35;}  /* tên món trong thẻ */
[data-testid="stHeaderActionElements"] {display: none;}  /* ẩn biểu tượng liên kết cạnh tiêu đề */
/* Việt hóa vài chữ tiếng Anh có sẵn của Streamlit 1.50 (ô tải ảnh, camera) */
[data-testid="InputInstructions"] {display: none;}
[data-testid="stFileUploaderDropzoneInstructions"] > div > span {font-size: 0;}
[data-testid="stFileUploaderDropzoneInstructions"] > div > span:first-child::after
    {content: "Kéo thả ảnh vào đây"; font-size: 1rem;}
[data-testid="stFileUploaderDropzoneInstructions"] > div > span:last-child::after
    {content: "Tối đa 10 MB · JPG, PNG, WEBP"; font-size: .85rem;}
[data-testid="stFileUploaderDropzone"] button {font-size: 0;}
[data-testid="stFileUploaderDropzone"] button::after {content: "Chọn ảnh"; font-size: 1rem;}
[data-testid="stCameraInputButton"] {font-size: 0;}
[data-testid="stCameraInputButton"]::after {content: "Chụp ảnh"; font-size: 1rem;}
[data-testid="stCameraInput"]:has(img[alt="Snapshot"]) [data-testid="stCameraInputButton"]::after
    {content: "Chụp lại";}
/* Màn hình điện thoại: thu gọn để thấy nút bấm sớm hơn */
@media (max-width: 640px) {
    .hero {padding: .9rem 1rem; border-radius: 14px;}
    .hero .title {font-size: 1.6rem;}
    .hero .slogan {font-size: .95rem;}
    .steps {grid-template-columns: 1fr; gap: .4rem;}
    .step {padding: .45rem .7rem; font-size: .84rem; line-height: 1.35;}
    .step .icon {font-size: 1.4rem;}
}
</style>
"""


# ---------------------------------------------------------------- Tiện ích chung
def get_api_key() -> str:
    """Khóa API chỉ đọc từ st.secrets, không bao giờ ghi trong code."""
    try:
        return str(st.secrets.get(config.SECRET_NAME, "")).strip()
    except Exception:  # chưa tạo file .streamlit/secrets.toml
        return ""


def read_json(path) -> dict:
    with open(path, encoding="utf-8") as file:
        return json.load(file)


def load_book() -> list:
    """Sổ món rẻ cho sinh viên (không dùng AI)."""
    return RecipeBook.model_validate(read_json(config.STUDENT_RECIPES)).recipes


def show_missing_key():
    st.error(
        "**Chưa có khóa API nên chưa gọi được AI.** Thêm `GEMINI_API_KEY` vào file "
        "`.streamlit/secrets.toml` rồi tải lại trang. Hoặc bấm **Xem ví dụ** để xem thử.",
        icon="🔑",
    )


def show_ai_error(error: Exception):
    """Báo lỗi bằng lời dễ hiểu: chuyện gì xảy ra và cần làm gì."""
    if isinstance(error, ai_client.QuotaError):
        st.error(
            "**Đã hết lượt gọi miễn phí.** Nội dung bạn nhập vẫn còn nguyên. Đợi khoảng 1 phút rồi "
            "bấm lại. Nếu vẫn bị thì đã hết lượt trong ngày: thử lại ngày mai, hoặc bấm **Xem ví dụ**.",
            icon="⏳",
        )
    elif isinstance(error, ai_client.InvalidKeyError):
        st.error(
            "**Khóa API không dùng được.** Kiểm tra lại `GEMINI_API_KEY` trong "
            "`.streamlit/secrets.toml`, rồi tải lại trang.",
            icon="🔑",
        )
    elif isinstance(error, ai_client.ImageError):
        st.error("**Không mở được ảnh này.** Hãy chọn một ảnh JPG hoặc PNG khác.", icon="🖼️")
    else:
        st.error(
            "**AI chưa trả lời được** (quá thời gian chờ hoặc dịch vụ đang lỗi). Nội dung bạn nhập vẫn "
            "còn nguyên. Kiểm tra mạng, đợi một chút rồi bấm lại. Hoặc bấm **Xem ví dụ**.",
            icon="📡",
        )


def empty_state(icon: str, title: str, text: str, button_key: str, on_click):
    """Màn hình chờ khi tab chưa có dữ liệu."""
    with st.container(border=True):
        st.markdown(
            f"<div class='empty'><div class='icon'>{icon}</div><b>{title}</b><br>{text}</div>",
            unsafe_allow_html=True,
        )
        _, middle, _ = st.columns([1, 1, 1])
        middle.button(
            "Xem ví dụ", icon="👀", key=button_key, on_click=on_click, width="stretch",
            help="Xem thử kết quả mẫu. Không cần khóa API, không tốn lượt gọi AI.",
        )


def render_test_details(saved: dict, key: str):
    """Mục "Chi tiết kiểm thử" dưới kết quả AI thật (ví dụ minh họa không gọi AI nên không có)."""
    info = saved.get("info")
    if not info:
        return
    record = {
        "model": info["model"], "phien_ban_prompt": info["prompt_version"], "thoi_diem": saved["time"],
        "dau_vao": saved["inputs"], "ket_qua_ai": json.loads(info["raw"]),
    }
    with st.expander("🧾 Chi tiết kiểm thử"):
        st.markdown(
            f"- Model đã trả lời: `{info['model']}`\n- Phiên bản prompt: `{info['prompt_version']}`\n"
            f"- Thời điểm: {saved['time']}")
        st.code(info["raw"], language="json")
        st.download_button(
            "Tải JSON", json.dumps(record, ensure_ascii=False, indent=2), icon="⬇️", key=key,
            file_name=f"nutrilens_{saved['time'].replace(':', '')}.json", mime="application/json",
            on_click="ignore")


# ---------------------------------------------------------------- Dữ liệu lưu giữa các lần chạy
def now() -> str:
    return tracker.now().replace(tzinfo=None).isoformat(timespec="seconds")


def save_meal(analysis: MealAnalysis, sample: bool, info: dict = None, inputs: dict = None):
    st.session_state["meal_id"] = st.session_state.get("meal_id", 0) + 1
    st.session_state["meal"] = {
        "id": st.session_state["meal_id"], "sample": sample, "data": analysis.model_dump(),
        "info": info, "inputs": inputs, "time": now(),
    }


def clear_meal():
    st.session_state["meal"] = None


def load_sample_meal():
    save_meal(MealAnalysis.model_validate(read_json(config.SAMPLE_MEAL)), sample=True)


def save_recipes(recipes: RecipeList, owned: list, sample: bool, info: dict = None, inputs: dict = None):
    st.session_state["recipes"] = {
        "sample": sample, "owned": owned, "data": recipes.model_dump(),
        "info": info, "inputs": inputs, "time": now(),
    }


def clear_recipes():
    st.session_state["recipes"] = None


def load_sample_recipes():
    data = read_json(config.SAMPLE_RECIPES)
    save_recipes(RecipeList.model_validate(data), data["fridge"], sample=True)


# ---------------------------------------------------------------- Đầu trang, thanh bên, chân trang
def render_header(show_steps: bool = True):
    st.markdown(
        "<div class='hero'><div class='title'>🥗 NutriLens AI</div>"
        "<div class='slogan'>Ăn gì, còn thiếu gì, trong tủ nấu được gì: xem một chỗ.</div></div>",
        unsafe_allow_html=True,
    )
    st.caption("ℹ️ Calo và mức tham khảo chỉ là ước tính, không thay lời khuyên của bác sĩ hay chuyên gia dinh dưỡng.")
    boxes = "".join(
        f"<div class='step'><div class='icon'>{icon}</div><div><b>{title}</b><br>{text}</div></div>"
        for icon, title, text in STEPS
    )
    if show_steps:  # người đã có hồ sơ thì không cần hướng dẫn nữa
        st.markdown(f"<div class='steps'>{boxes}</div>", unsafe_allow_html=True)


def render_sidebar():
    with st.sidebar:
        target = session.target()
        if target:
            st.markdown(f"**🎯 Mức của bạn:** {target['kcal']:.0f} kcal/ngày · đạm {target['protein']:.0f} g")
        st.header("⚙️ Thông tin bữa ăn", anchor=False)
        st.caption("Dùng khi chụp món và gợi ý món. Đổi lúc nào, kết quả cập nhật lúc đó.")
        st.session_state.setdefault("people", 2 if not target else 1)
        st.session_state.setdefault("max_kcal", 600)
        people = st.number_input(
            "👥 Số người ăn", min_value=1, max_value=6, step=1, key="people",
            placeholder="Ví dụ: 2", help="Calo mỗi người = tổng calo chia cho số người.",
        )
        max_kcal = st.slider(
            "🔥 Calo tối đa mỗi người", min_value=200, max_value=1200, step=50,
            format="%d kcal", key="max_kcal",
            help="Đĩa vượt mức này sẽ bị cảnh báo. Món gợi ý vượt mức này sẽ bị loại.",
        )
        allergies = st.multiselect(
            "🚫 Dị ứng", list(rules.ALLERGENS), key="allergies",
            placeholder="Ví dụ: Tôm / hải sản",
            help="Chọn một hay nhiều. Hải sản gồm cả cá, nước mắm, mắm tôm, dầu hào.",
        )

        st.divider()
        st.subheader("👩‍💻 Nhóm thực hiện", anchor=False)
        st.markdown("\n".join(f"- **{name}** — {role}" for name, role in config.TEAM))
        if config.GITHUB_URL:
            st.link_button("Mã nguồn trên GitHub", config.GITHUB_URL, icon="🐙", width="stretch")
        else:
            st.button("GitHub (chưa có link)", icon="🐙", disabled=True, width="stretch")
    return int(people), int(max_kcal), allergies


def render_footer():
    st.divider()
    st.caption(
        "📚 Số liệu dinh dưỡng: USDA FoodData Central (SR Legacy); món Việt còn thiếu sẽ bổ sung "
        "từ Bảng thành phần thực phẩm Việt Nam 2007.  \n"
        "🎯 Mức tham khảo: Mifflin-St Jeor, WHO, ISSN, IOM, EFSA.  \n"
        "🤖 Nhận diện ảnh, gợi ý món và trò chuyện: Google Gemini."
    )


# ---------------------------------------------------------------- Tab 1: Chụp món ăn
def slider_range(low: float, high: float):
    """Giá trị mặc định (giữa khoảng AI ước tính), giá trị lớn nhất và bước của thanh kéo."""
    top = max(50, math.ceil(high * 2 / 50) * 50)
    step = 5 if top > 100 else 1
    default = int(round((low + high) / 2 / step) * step)
    return min(default, top), top, step


def run_analysis(photo, api_key: str, table: dict):
    if photo is None:
        st.warning("**Chưa có ảnh.** Hãy tải ảnh lên hoặc chụp một tấm, rồi bấm lại.", icon="🖼️")
        return
    if not api_key:
        show_missing_key()
        return
    clear_meal()
    try:
        with st.spinner("Đang nhận diện món ăn… (mất vài giây)"):
            analysis, info = ai_client.analyze_meal(
                ai_client.create_client(api_key), photo.getvalue(), nutrition.food_names(table))
    except ai_client.AIError as error:
        show_ai_error(error)
        return
    save_meal(analysis, sample=False, info=info, inputs={"tep_anh": getattr(photo, "name", "camera")})


def show_meal_summary(result: dict, people: int, max_kcal: int, allergens: dict):
    for allergen, items in allergens.items():
        st.error(
            f"**Có chất gây dị ứng: {allergen}** ({', '.join(items)}). "
            "Người dị ứng không nên ăn món này.",
            icon="🚫",
        )
    missing = result["missing"]
    if len(missing) == len(result["rows"]):
        st.warning(
            "**Chưa tính được calo** vì chưa nguyên liệu nào có số liệu trong bảng: "
            f"{', '.join(missing)}.",
            icon="📋",
        )
        return

    total, per_person = result["total"], result["per_person"]
    left, right = st.columns(2)
    left.metric("🍽️ Calo cả đĩa", f"{total:.0f} kcal", border=True)
    right.metric(f"👤 Calo mỗi người (chia {people})", f"{per_person:.0f} kcal", border=True)
    ratio = per_person / max_kcal
    st.progress(min(ratio, 1.0), text=f"Mỗi người: {per_person:.0f} / {max_kcal} kcal ({ratio:.0%} giới hạn)")

    note = "Tạm tính: " if missing else ""
    if per_person <= max_kcal:
        st.success(f"**{note}Trong giới hạn.** Mỗi người còn dư {max_kcal - per_person:.0f} kcal.", icon="✅")
    else:
        st.warning(
            f"**{note}Vượt giới hạn {per_person - max_kcal:.0f} kcal mỗi người.** "
            "Thử giảm tinh bột hoặc dầu ăn ở các thanh kéo bên dưới.",
            icon="⚠️",
        )
    if missing:
        st.warning(
            f"**Chưa có số liệu cho: {', '.join(missing)}.** Calo ở trên chưa tính phần này, "
            "nên thực tế cao hơn.",
            icon="📋",
        )


def show_calculation(result: dict, people: int, guessed: set):
    with st.expander("🧮 Xem cách tính"):
        st.latex(r"E = \frac{1}{n}\sum_{i}\frac{m_i \cdot e_i}{100}")
        st.markdown(
            f"- **E**: calo mỗi người (kcal)\n- **n** = {people}: số người ăn\n"
            "- **mᵢ**: khối lượng nguyên liệu i (gram)\n"
            "- **eᵢ**: kcal trong 100 g, lấy từ file `data/nutrition.csv`"
        )
        st.dataframe(
            [{
                "Nguyên liệu": row["name"] + (" (đoán)" if row["name"] in guessed else ""),
                "Tính theo": row["matched"] or "—",
                "Gram": f"{row['grams']:.0f}",
                "kcal/100 g": "chưa có" if row["kcal"] is None else f"{row['kcal_per_100g']:g}",
                "kcal": "—" if row["kcal"] is None else f"{row['kcal']:.0f}",
                "Nguồn": row["source"],
            } for row in result["rows"]],
            hide_index=True, width="stretch",
        )
        st.markdown(f"**E = {result['total']:.0f} ÷ {people} = {result['per_person']:.0f} kcal/người**")


def render_meal_result(meal: dict, table: dict, people: int, max_kcal: int, allergies: list):
    analysis = MealAnalysis.model_validate(meal["data"])
    if meal["sample"]:
        st.info(
            "**Ví dụ minh họa.** Đây là dữ liệu mẫu để xem thử, không phải kết quả AI đọc ảnh của bạn.",
            icon="🧪",
        )
    if not analysis.image_clear:
        st.warning("**Ảnh hơi tối hoặc mờ, kết quả kém chắc chắn. Nên chụp lại.**", icon="🌫️")
    if not analysis.is_food or not analysis.ingredients:
        st.warning(
            "**Ảnh này có vẻ không phải món ăn.** Hãy chụp rõ đĩa thức ăn, đủ sáng, rồi thử lại.",
            icon="🤔",
        )
        render_test_details(meal, f"dl_meal_{meal['id']}")
        st.button("Xóa kết quả", icon="↩️", key="clear_meal_btn", on_click=clear_meal)
        return
    guessed = {item.name for item in analysis.ingredients if not item.visible}
    st.subheader(f"🍲 {analysis.dish_name}", anchor=False)
    summary = st.container()  # chừa chỗ phía trên, điền sau khi đọc các thanh kéo

    amounts = []
    with st.container(border=True):
        st.markdown("**⚖️ Chỉnh khẩu phần**")
        st.caption("Kéo cho đúng đĩa của bạn. Calo đổi ngay, không gọi lại AI."
                   + (" **(đoán)** = AI không nhìn thấy rõ trong ảnh." if guessed else ""))
        columns = st.columns(2)
        for index, item in enumerate(analysis.ingredients):
            default, top, step = slider_range(item.grams_min, item.grams_max)
            grams = columns[index % 2].slider(
                f"{item.name.capitalize()}{'' if item.visible else ' (đoán)'} (gram)",
                min_value=0, max_value=top, value=default,
                step=step, key=f"gram_{meal['id']}_{index}",
                help=f"Ước tính {item.grams_min:.0f}–{item.grams_max:.0f} g. Thanh bắt đầu ở giữa khoảng này.",
            )
            amounts.append((item.name, grams))

    result = nutrition.calculate(amounts, people, table)
    allergens = rules.find_allergens([item.name for item in analysis.ingredients], allergies, table)
    for allergen in allergies:  # tên món cũng có thể lộ chất dị ứng, ví dụ "bún mắm"
        if allergen not in allergens and rules.text_has_allergen(analysis.dish_name, allergen):
            allergens[allergen] = ["theo tên món"]
    with summary:
        show_meal_summary(result, people, max_kcal, allergens)
    show_calculation(result, people, guessed)
    render_meal_actions(meal, analysis.dish_name, amounts, people, table)
    render_test_details(meal, f"dl_meal_{meal['id']}")
    st.button("Xóa kết quả", icon="↩️", key="clear_meal_btn", on_click=clear_meal)


def log_meal_photo(name: str, amounts: list, table: dict):
    """Ghi phần mình đã ăn (một phần của cả đĩa) vào nhật ký."""
    share = st.session_state["photo_share"] / 100
    eaten = [(item, grams * share) for item, grams in amounts]
    values, missing = nutrition.total_portions(eaten, table)
    today_view.add_entry(tracker.make_entry(
        name, sum(g for _, g in eaten), st.session_state["photo_meal"], tracker.today(),
        tracker.now().strftime("%H:%M"), values, missing))


def render_meal_actions(meal: dict, dish: str, amounts: list, people: int, table: dict):
    name = dish + (" (ví dụ)" if meal["sample"] else "")
    with st.container(border=True):
        st.markdown("**📒 Ghi vào nhật ký**")
        a, b = st.columns(2)
        st.session_state.setdefault("photo_meal", tracker.default_meal(tracker.now().hour))
        a.selectbox("Bữa", tracker.MEALS, key="photo_meal")
        b.number_input("Bạn ăn bao nhiêu % của đĩa?", 5, 100, value=round(100 / people), step=5,
                       key="photo_share")
        st.button("Ghi phần này", icon="📒", key="log_photo_btn", on_click=log_meal_photo,
                  args=(name, amounts, table), width="stretch")
    if session.user()["fridge"]:
        with st.expander("🧊 Món này mình tự nấu: trừ nguyên liệu trong tủ lạnh"):
            done_key = f"{meal['time']}_{meal['id']}"
            if st.session_state.get("deducted_meal") == done_key:
                st.success("Đã trừ nguyên liệu của món này.", icon="✅")
            elif fridge_view.deduction_panel(amounts, table, f"meal_{meal['id']}"):
                st.session_state["deducted_meal"] = done_key
                st.rerun()


def render_photo_tab(table: dict, api_key: str, people: int, max_kcal: int, allergies: list):
    st.markdown("🔒 *Ảnh không được lưu lại. Không chụp mặt người hoặc giấy tờ.*")
    mode = st.radio(
        "Bạn muốn đưa ảnh bằng cách nào?", [UPLOAD, CAMERA], horizontal=True, key="photo_mode",
        on_change=clear_meal, help="Trên điện thoại, 'Tải ảnh lên' cũng cho phép chụp ảnh mới.",
    )
    if mode == UPLOAD:
        photo = st.file_uploader(
            "Ảnh món ăn (JPG, PNG, WEBP)", type=["jpg", "jpeg", "png", "webp"], key="photo_file",
            on_change=clear_meal,
            help="Tối đa 10 MB. Nên chụp từ trên xuống, đủ sáng, thấy cả đĩa.",
        )
        if photo is not None:
            st.image(photo, caption="Ảnh bạn đã chọn", width=360)
    else:
        st.caption("Nếu khung bên dưới đòi quyền camera, hãy bấm **Cho phép (Allow)** trên trình duyệt.")
        photo = st.camera_input(
            "Chụp món ăn", key="photo_camera", on_change=clear_meal,
            help="Trình duyệt sẽ hỏi quyền dùng camera: hãy bấm Cho phép (Allow).",
        )

    if st.button("Phân tích món ăn", type="primary", icon="🔍", key="analyze_btn", width="stretch",
                 help="Gửi ảnh cho Google Gemini để nhận diện món và ước tính khối lượng."):
        run_analysis(photo, api_key, table)

    meal = st.session_state.get("meal")
    if meal:
        render_meal_result(meal, table, people, max_kcal, allergies)
    elif photo is None:
        empty_state("🍽️", "Tải ảnh món ăn để bắt đầu",
                    "Chưa có ảnh? Xem trước kết quả trông thế nào.", "sample_meal_btn", load_sample_meal)
    else:
        empty_state("👆", "Ảnh đã sẵn sàng",
                    "Bấm <b>Phân tích món ăn</b> để biết calo.", "sample_meal_btn", load_sample_meal)


# ---------------------------------------------------------------- Tab 2: Tủ lạnh của tôi
def run_suggestion(parsed: dict, owned: list, entries: list, api_key: str, table: dict, people: int,
                   max_time: int, max_kcal: int, allergies: list, max_buy: int, pantry: list,
                   vegetarian: bool):
    # Kiểm tra đầu vào trước, sai thì không gọi AI
    if parsed["negative"]:
        st.warning("**Chưa gọi AI** vì có khối lượng không hợp lệ. Sửa ô nhập rồi bấm lại.", icon="✏️")
        return
    if not owned:
        st.warning(
            "**Hãy nhập nguyên liệu.** Bấm chọn ở hàng nút phía trên hoặc gõ vào ô nhập.", icon="🥕")
        return
    if not api_key:
        show_missing_key()
        return
    clear_recipes()
    try:
        with st.spinner("Đang nghĩ món ngon từ tủ lạnh của bạn…"):
            recipes, info = ai_client.suggest_recipes(
                ai_client.create_client(api_key), entries, people, max_time, max_kcal, allergies,
                nutrition.food_names(table), max_buy=max_buy, pantry=pantry, vegetarian=vegetarian)
    except ai_client.AIError as error:
        show_ai_error(error)
        return
    inputs = {
        "nguyen_lieu": entries, "so_nguoi": people, "calo_toi_da": max_kcal, "phut_toi_da": max_time,
        "di_ung": allergies, "an_chay": vegetarian, "mua_them_toi_da": max_buy, "gia_vi_co_san": pantry,
    }
    save_recipes(recipes, owned, sample=False, info=info, inputs=inputs)


def render_recipe_card(item: dict, people: int, group: str, table: dict):
    """group: tên nhóm thẻ kèm số thứ tự, để mỗi nút có khóa riêng."""
    recipe = item["recipe"]
    factor = people / item["servings"]  # đổi khối lượng theo số người đang chọn
    grams = {i.name: i.grams * factor for i in recipe.ingredients}
    with st.container(border=True):
        st.subheader(recipe.name, anchor=False)
        st.markdown(f"⏱ **{recipe.time_minutes}** phút  \n🔥 **{item['kcal_per_person']:.0f}** kcal/người")
        if item["to_buy"]:
            st.badge(f"Cần mua thêm {len(item['to_buy'])} thứ", icon="🛒", color="orange")
            st.markdown("**Mua:** " + ", ".join(f"{name} ({grams[name]:.0f} g)" for name in item["to_buy"]))
        else:
            st.badge("Đủ nguyên liệu", icon="✅", color="green")
        if item.get("extras"):
            st.caption("✨ Có thêm thì ngon: " + ", ".join(item["extras"]))
        if item["missing"]:
            st.caption("📋 Chưa tính calo của: " + ", ".join(item["missing"]))
        with st.expander("🥬 Nguyên liệu"):
            st.markdown("\n".join(
                f"- {name}: **{amount:.0f} g**" + (" 🛒" if name in item["to_buy"] else "")
                for name, amount in grams.items()))
            st.caption(f"Khối lượng cho {people} người." + (" 🛒 = cần mua." if item["to_buy"] else ""))
        with st.expander("👩‍🍳 Các bước"):
            st.markdown("\n".join(f"{n}. {step}" for n, step in enumerate(recipe.steps, 1)))
        if item.get("urgent"):
            st.caption("♻️ Dùng đồ sắp hết hạn: " + ", ".join(item["urgent"]))
        if session.user()["fridge"] and st.button(
                "Đã nấu món này", icon="🍳", key=f"cook_{group}_{recipe.name}", width="stretch",
                help="Trừ nguyên liệu khỏi tủ lạnh đã lưu."):
            fridge_view.cooked_dialog(recipe.name, list(grams.items()), table)


def render_card_grid(items: list, people: int, group: str, table: dict):
    """Xếp thẻ món thành các hàng 3 ô."""
    for start in range(0, len(items), CARDS_PER_ROW):
        columns = st.columns(CARDS_PER_ROW)
        for offset, (column, item) in enumerate(zip(columns, items[start:start + CARDS_PER_ROW])):
            with column:
                render_recipe_card(item, people, f"{group}_{start + offset}", table)


def render_card_group(items: list, people: int, toggle_key: str, table: dict):
    """Hiện 3 món đầu; còn nhiều hơn thì có công tắc "Xem thêm"."""
    show_all = len(items) > CARDS_PER_ROW and st.session_state.get(toggle_key, False)
    render_card_grid(items if show_all else items[:CARDS_PER_ROW], people, toggle_key, table)
    if len(items) > CARDS_PER_ROW:
        st.toggle(f"Xem thêm {len(items) - CARDS_PER_ROW} món", key=toggle_key)


def describe_rejected(rejected: list) -> str:
    """Ví dụ: "Đã loại: 1 món vượt giới hạn calo, 1 món nấu quá lâu." """
    counts = {}
    for item in rejected:
        reason = item["reasons"][0]
        counts[reason] = counts.get(reason, 0) + 1
    if not counts:
        return ""
    return "Đã loại: " + ", ".join(f"{n} món {rules.REASON_TEXT[r]}" for r, n in counts.items()) + "."


def render_recipes(state: dict, table: dict, people: int, max_kcal: int, max_time: int,
                   allergies: list, max_buy: int, pantry: list, vegetarian: bool):
    answer = RecipeList.model_validate(state["data"])
    if state["sample"]:
        st.info(
            f"**Ví dụ minh họa.** Tủ lạnh mẫu có: {', '.join(state['owned'])}. "
            "Đây không phải kết quả AI cho nguyên liệu của bạn.",
            icon="🧪",
        )
    if rules.all_not_food(state["owned"], answer.not_food):
        st.error(f"**Hãy nhập thực phẩm.** Không nấu ăn được từ: {', '.join(answer.not_food)}.", icon="🚫")
    else:
        if answer.not_food:
            st.warning(f"**Đã bỏ qua vì không phải thực phẩm:** {', '.join(answer.not_food)}.", icon="🧹")
        if answer.assumptions:
            with st.container(border=True):
                st.markdown("**📝 AI đã giả định** (ước tính, không phải số đo):\n\n"
                            + "\n".join(f"- {line}" for line in answer.assumptions))
                st.caption("Nếu giả định sai, ghi rõ số lượng và đơn vị rồi bấm **Gợi ý món** lại.")
        render_recipe_list(answer, state["owned"], table, people, max_kcal, max_time, allergies,
                           max_buy, pantry, vegetarian)
    render_test_details(state, "dl_recipes")
    st.button("Xóa kết quả", icon="↩️", key="clear_recipes_btn", on_click=clear_recipes)


def render_recipe_list(answer: RecipeList, owned: list, table: dict, people: int, max_kcal: int,
                       max_time: int, allergies: list, max_buy: int, pantry: list, vegetarian: bool):
    st.subheader("🍽️ Món gợi ý cho bạn", anchor=False)
    if len(owned) <= 2:
        st.caption("Bạn mới có ít nguyên liệu nên số món nấu được bị giới hạn.")
    if not answer.recipes:
        st.warning("**AI chưa nghĩ ra món phù hợp.** Hãy thêm nguyên liệu hoặc cho mua thêm.", icon="🤔")
        return
    # Lọc lại mỗi lần chạy, nên đổi điều kiện là thấy ngay
    usable = [r for r in answer.recipes if not rules.uses_any(r, answer.not_food)]
    accepted, rejected = rules.filter_recipes(
        usable, table, max_kcal, max_time, allergies, people, owned,
        max_buy=max_buy, pantry=pantry, vegetarian=vegetarian)
    if not accepted:
        st.warning(
            f"**Chưa món nào đạt điều kiện.** {describe_rejected(rejected)} Thử cho mua thêm nhiều hơn, "
            "tăng calo tối đa hoặc thời gian nấu, rồi bấm **Gợi ý món** lại.",
            icon="😕",
        )
        return
    st.caption(
        f"Trong {len(answer.recipes)} món được đề xuất, ứng dụng giữ lại {len(accepted)} món đạt điều kiện. "
        f"{describe_rejected(rejected)}"
    )
    render_card_grid(accepted, people, "ai", table)


def render_student_corner(results: list, book_size: int, people: int, max_buy: int, table: dict):
    """Gợi ý tức thì từ sổ món: nấu được ngay / mua thêm một chút / nên mua gì."""
    st.divider()
    st.subheader("🎓 Góc sinh viên tiết kiệm", anchor=False)
    st.caption(
        f"Tự hiện ngay khi bạn chọn đồ, lấy từ sổ {book_size} món rẻ. "
        "Miễn phí: không cần khóa API, không tốn lượt AI."
    )
    ready = [item for item in results if not item["to_buy"]]
    need = [item for item in results if 0 < len(item["to_buy"]) <= max_buy]

    st.markdown(f"##### ✅ Nấu được ngay, không cần mua gì ({len(ready)} món)")
    if ready:
        render_card_group(ready, people, "more_ready", table)
    else:
        st.info("Chưa có món nào nấu được ngay. Chọn thêm đồ bạn đang có, hoặc xem gợi ý mua bên dưới.", icon="🧺")

    tips = rules.best_purchases(results)
    if tips:
        with st.container(border=True):
            st.markdown("**💡 Chỉ mua thêm 1 thứ thì nên mua gì?**")
            st.markdown("\n".join(
                f"- Mua **{name}** → nấu thêm được {len(dishes)} món: {', '.join(dishes)}"
                for name, dishes in tips))

    if max_buy > 0:
        st.markdown(f"##### 🛒 Mua thêm một chút là nấu được ({len(need)} món)")
        if need:
            render_card_group(need, people, "more_need", table)
        else:
            st.info("Chưa có món nào chỉ cần mua thêm ít như vậy.", icon="🛒")


def mark_urgent(results: list, urgent: list, table: dict) -> list:
    """Đưa món dùng được nhiều đồ sắp hết hạn lên trước (giữ thứ tự cũ cho các món bằng nhau)."""
    names = {inventory.canonical(item["name"], table): item["name"] for item in urgent}
    for item in results:
        item["urgent"] = [names[key] for key in dict.fromkeys(
            inventory.canonical(i.name, table) for i in item["recipe"].ingredients) if key in names]
    return sorted(results, key=lambda item: -len(item["urgent"]))


def render_fridge_tab(table: dict, api_key: str, people: int, max_kcal: int, allergies: list):
    stored = fridge_view.render(table, api_key)  # đồ đã lưu trong tủ lạnh (chưa quá hạn)
    picks = st.pills(
        "Chọn nhanh nguyên liệu bạn đang có", QUICK_PICKS, selection_mode="multi", key="quick_picks",
        help="Bấm để chọn, bấm lần nữa để bỏ.",
    )
    text = st.text_area(
        "Nguyên liệu khác trong tủ lạnh", key="fridge_text", height=100,
        placeholder="Ví dụ: 2 quả trứng, 2 quả cà chua, 1 bìa đậu hũ…",
        help="Ngăn cách bằng dấu phẩy hoặc xuống dòng. Ghi số lượng hay không đều được.",
    )
    parsed = rules.parse_input(text)
    if parsed["negative"]:
        st.error(f"**Khối lượng không hợp lệ:** {', '.join(parsed['negative'])}. "
                 "Khối lượng phải lớn hơn 0.", icon="⛔")
    if parsed["zero"]:
        st.info(f"**Đã bỏ dòng khối lượng 0:** {', '.join(parsed['zero'])}. "
                "Muốn dùng thì sửa lại số lượng.", icon="✂️")
    max_buy = st.radio(
        "🛒 Bạn chịu mua thêm mấy thứ?", list(BUY_OPTIONS), index=2, horizontal=True, key="max_buy",
        format_func=BUY_OPTIONS.get, help="Chọn 'Không mua gì' để chỉ xem món nấu được bằng đồ đang có.",
    )
    has_pantry = st.checkbox(
        "🧂 Mình có sẵn gia vị cơ bản", value=True, key="has_pantry",
        help="Muối, đường, tiêu, nước mắm, nước tương, dầu ăn, hạt nêm, bột ngọt. "
             "Bỏ chọn nếu chưa có: chúng sẽ được tính vào đồ cần mua.",
    )
    vegetarian = st.checkbox(
        "🥦 Ăn chay (không thịt, cá)", key="vegetarian",
        help="Loại món có thịt, cá, hải sản, nước mắm thường, dầu hào, hạt nêm. Trứng vẫn dùng được.",
    )
    pantry = rules.PANTRY if has_pantry else rules.NO_PANTRY
    if vegetarian:
        pantry = [item for item in pantry if not rules.text_has_meat(item)]
    max_time = st.select_slider(
        "⏱ Thời gian nấu tối đa", options=TIME_OPTIONS, value=30, key="max_time",
        format_func=lambda minutes: f"{minutes} phút", help="Món nấu lâu hơn sẽ bị loại.",
    )

    stored_names = [item["name"] for item in stored]
    owned = rules.merge_ingredients(stored_names, picks, parsed["names"])
    typed = {nutrition.normalize(name) for name in parsed["names"]}
    # Gửi cho AI nguyên văn người dùng nhập (còn số lượng), thêm các nút đã bấm mà chưa gõ
    listed = typed | {nutrition.normalize(name) for name in stored_names}
    entries = inventory.entries_for_ai(stored, tracker.today()) \
        + [p for p in picks or [] if nutrition.normalize(p) not in listed] + parsed["entries"]
    book = load_book()
    results = rules.suggest_from_book(
        book, table, owned, max_kcal, max_time, allergies, people, pantry, vegetarian) if owned else []
    results = mark_urgent(results, inventory.expiring(stored, tracker.today()), table)
    if owned:
        st.markdown(f"🧺 **Đã chọn {len(owned)} nguyên liệu:** {', '.join(owned)}")
        unknown = [name for name in owned if nutrition.find_food(name, table) is None]
        if unknown:
            st.warning(
                f"**Chưa có trong bảng dinh dưỡng: {', '.join(unknown)}.** Vẫn gợi ý món được, nhưng "
                "calo phần này có thể chưa tính. Thử ghi tên cụ thể hơn, ví dụ 'cá basa' thay cho 'cá'.",
                icon="📋",
            )
        for allergen, items in rules.find_allergens(owned, allergies, table).items():
            st.error(
                f"**{', '.join(items)}** thuộc nhóm dị ứng **{allergen}** bạn đã chọn. "
                "Món gợi ý sẽ không dùng.",
                icon="🚫",
            )
        meat = rules.find_meat(owned, table) if vegetarian else []
        if meat:
            st.warning(f"**{', '.join(meat)}** không phải đồ chay. Món gợi ý sẽ không dùng.", icon="🥦")
        ready_count = sum(1 for item in results if not item["to_buy"])
        need_count = sum(1 for item in results if 0 < len(item["to_buy"]) <= max_buy)
        more = f", thêm **{need_count} món** nếu mua {BUY_OPTIONS[max_buy].lower()}" if max_buy else ""
        st.success(
            f"**{ready_count} món nấu được ngay**{more}. Xem ở **Góc sinh viên tiết kiệm** bên dưới.",
            icon="⚡",
        )

    st.info(
        f"**Đang áp dụng:** 👥 {people} người · 🔥 tối đa {max_kcal} kcal/người · "
        f"⏱ tối đa {max_time} phút · 🛒 {BUY_OPTIONS[max_buy].lower()} · "
        f"🚫 dị ứng: {', '.join(allergies) or 'không'}" + (" · 🥦 ăn chay" if vegetarian else ""),
    )
    if st.button("Gợi ý món", type="primary", icon="🍳", key="suggest_btn", width="stretch",
                 help="Nhờ AI Gemini nghĩ thêm món mới. Cần khóa API và ít nhất 1 nguyên liệu."):
        run_suggestion(parsed, owned, entries, api_key, table, people, max_time, max_kcal, allergies,
                       max_buy, pantry, vegetarian)

    state = st.session_state.get("recipes")
    if state:
        render_recipes(state, table, people, max_kcal, max_time, allergies, max_buy, pantry, vegetarian)
    if owned:
        render_student_corner(results, len(book), people, max_buy, table)
    elif not state:
        empty_state("🧊", "Chọn đồ bạn đang có",
                    "Món nấu được ngay và đồ cần mua sẽ tự hiện ra.", "sample_recipes_btn",
                    load_sample_recipes)


# ---------------------------------------------------------------- Chương trình chính
def main():
    st.set_page_config(page_title="NutriLens AI", page_icon="🥗", layout="wide")
    st.markdown(CSS, unsafe_allow_html=True)
    try:
        table = nutrition.load_table()
    except (OSError, ValueError, KeyError) as error:
        st.error(f"**Không đọc được bảng dinh dưỡng** (`data/nutrition.csv`). Chi tiết: {error}", icon="📋")
        st.stop()

    api_key = get_api_key()
    user = session.load_user()
    people, max_kcal, allergies = render_sidebar()
    render_header(show_steps=not user.get("profile"))

    # Người mới: hỏi thông tin tạo hồ sơ trước (có nút bỏ qua)
    if not user.get("profile") and not st.session_state.get("skip_profile"):
        profile_view.render_onboarding()
        render_footer()
        return

    if not api_key:
        st.info(
            "**Chưa có khóa Gemini API.** Thêm `GEMINI_API_KEY` vào `.streamlit/secrets.toml` "
            "(xem README), hoặc bấm **Xem ví dụ** ở tab chụp món và tủ lạnh.",
            icon="🔑",
        )

    today_tab, photo_tab, fridge_tab, compare_tab, report_tab, chat_tab, profile_tab = st.tabs(
        ["🏠 Hôm nay", "📷 Chụp món ăn", "🧊 Tủ lạnh của tôi", "⚖️ So sánh", "📊 Báo cáo",
         "💬 Trợ lý AI", "👤 Hồ sơ"])
    # Vẽ tab chụp món trước để món vừa ghi hiện ngay ở tab Hôm nay
    with photo_tab:
        render_photo_tab(table, api_key, people, max_kcal, allergies)
    with fridge_tab:
        render_fridge_tab(table, api_key, people, max_kcal, allergies)
    with today_tab:
        today_view.render(table, load_book())
    with compare_tab:
        compare_view.render(table, load_book(), api_key)
    with report_tab:
        report_view.render(api_key)
    with chat_tab:
        chat_view.render(api_key)
    with profile_tab:
        profile_view.render(api_key)
    render_footer()


main()
