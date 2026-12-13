"""Hỏi thông tin tạo hồ sơ, hiện mức tham khảo, tư vấn, sao lưu."""
import streamlit as st

import ai_client
import rules
import session
import storage
import targets
import tracker

FIELDS = ("sex", "age", "height_cm", "weight_kg", "activity", "goal", "target_weight", "weeks",
          "meals_per_day", "diet", "allergies", "conditions", "new_to_calories")


def _save_profile(prefix: str):
    """Chạy khi bấm nút Lưu: kiểm tra rồi ghi hồ sơ."""
    profile = {name: st.session_state.get(f"{prefix}_{name}") for name in FIELDS}
    missing = [label for name, label in (("sex", "giới tính"), ("age", "tuổi"), ("height_cm", "chiều cao"),
                                         ("weight_kg", "cân nặng"), ("activity", "mức vận động"))
               if not profile[name]]
    error = ""
    if missing:
        error = f"Bạn chưa điền: {', '.join(missing)}."
    elif profile["goal"] == "lose_fat" and (profile["target_weight"] or 0) > profile["weight_kg"]:
        error = "Bạn chọn giảm cân nhưng cân nặng muốn đạt lại cao hơn hiện tại."
    elif profile["goal"] == "gain_weight" and profile["target_weight"] and \
            profile["target_weight"] < profile["weight_kg"]:
        error = "Bạn chọn tăng cân nhưng cân nặng muốn đạt lại thấp hơn hiện tại."
    st.session_state[f"{prefix}_error"] = error
    if error:
        return
    data = session.user()
    data["profile"] = profile
    today = tracker.today().isoformat()
    data["weights"] = [w for w in data["weights"] if w["date"] != today] + [
        {"date": today, "kg": profile["weight_kg"]}]
    session.persist()
    session.apply_to_sidebar()
    st.session_state["just_saved"] = True


def profile_form(prefix: str, current: dict = None):
    current = current or {}

    def index(options, name, default=None):
        value = current.get(name, default)
        return options.index(value) if value in options else None

    with st.form(f"{prefix}_form"):
        st.markdown("**1. Cơ thể của bạn**")
        st.radio("Giới tính (dùng cho công thức)", targets.SEXES, index=index(targets.SEXES, "sex"),
                 horizontal=True, key=f"{prefix}_sex")
        a, b, c = st.columns(3)
        a.number_input("Tuổi", 13, 90, value=current.get("age"), step=1, key=f"{prefix}_age",
                       placeholder="19")
        b.number_input("Chiều cao (cm)", 120, 220, value=current.get("height_cm"), step=1,
                       key=f"{prefix}_height_cm", placeholder="165")
        c.number_input("Cân nặng (kg)", 30.0, 200.0, value=current.get("weight_kg"), step=0.5,
                       key=f"{prefix}_weight_kg", placeholder="55")

        st.markdown("**2. Thói quen**")
        activity = list(targets.ACTIVITY)
        st.selectbox("Bạn vận động thế nào?", activity, index=index(activity, "activity"),
                     format_func=lambda k: targets.ACTIVITY[k][0], key=f"{prefix}_activity",
                     placeholder="Chọn một mức")
        a, b = st.columns(2)
        a.selectbox("Bạn ăn mấy bữa mỗi ngày?", [1, 2, 3, 4, 5, 6],
                    index=index([1, 2, 3, 4, 5, 6], "meals_per_day", 3), key=f"{prefix}_meals_per_day")
        diets = list(targets.DIETS)
        b.selectbox("Bạn đang theo chế độ ăn nào?", diets, index=index(diets, "diet", "auto"),
                    format_func=targets.DIETS.get, key=f"{prefix}_diet")

        st.markdown("**3. Mục tiêu hình thể**")
        goals = list(targets.GOALS)
        st.selectbox("Bạn muốn gì?", goals, index=index(goals, "goal", "auto"),
                     format_func=targets.GOALS.get, key=f"{prefix}_goal")
        a, b = st.columns(2)
        a.number_input("Cân nặng muốn đạt (kg)", 30.0, 200.0, value=current.get("target_weight"), step=0.5,
                       key=f"{prefix}_target_weight", placeholder="Bỏ trống nếu không đổi cân",
                       help="Muốn giảm hoặc tăng mấy kí thì điền cân nặng mong muốn.")
        b.number_input("Trong bao nhiêu tuần?", 2, 104, value=current.get("weeks", 12), step=1,
                       key=f"{prefix}_weeks")
        st.checkbox("Mình mới tìm hiểu về calo, cần hướng dẫn từ đầu",
                    value=current.get("new_to_calories", False), key=f"{prefix}_new_to_calories")

        st.markdown("**4. An toàn**")
        st.multiselect("Dị ứng", list(rules.ALLERGENS), default=current.get("allergies", []),
                       key=f"{prefix}_allergies", placeholder="Không có thì bỏ trống")
        st.multiselect("Tình trạng cần lưu ý", list(targets.CONDITIONS),
                       default=current.get("conditions", []), format_func=targets.CONDITIONS.get,
                       key=f"{prefix}_conditions", placeholder="Không có thì bỏ trống")
        st.form_submit_button("Lưu hồ sơ và xem mức tham khảo", type="primary", icon="✅",
                              width="stretch", on_click=_save_profile, args=(prefix,))
    if st.session_state.get(f"{prefix}_error"):
        st.error(st.session_state[f"{prefix}_error"], icon="✏️")


def _skip():
    st.session_state["skip_profile"] = True


def _open_code():
    if not session.open_code(st.session_state.get("old_code", "")):
        st.session_state["code_error"] = True


def render_onboarding():
    st.subheader("👋 Trả lời vài câu để có mức tham khảo của riêng bạn", anchor=False)
    st.caption("Mất khoảng 1 phút. Lần sau mở lại đúng địa chỉ trang là không phải điền lại. "
               "Thông tin được lưu trên máy chủ chạy ứng dụng và xóa được ở tab Hồ sơ.")
    if st.session_state.get("code_not_found"):
        st.warning("Không tìm thấy hồ sơ của mã trên địa chỉ trang. Bạn có thể tạo lại hoặc dùng file sao lưu.",
                   icon="🔎")
    st.button("Bỏ qua, dùng thử trước", icon="⏭️", key="skip_btn", on_click=_skip)
    with st.expander("Mình đã có hồ sơ"):
        st.text_input("Mã hồ sơ", key="old_code", placeholder="Dán mã gồm 16 ký tự")
        st.button("Mở hồ sơ", key="open_code_btn", on_click=_open_code)
        if st.session_state.pop("code_error", False):
            st.error("Không tìm thấy hồ sơ với mã này.", icon="🔎")
        render_restore("onboarding")
    profile_form("new")


def render_targets(target: dict):
    a, b, c = st.columns(3)
    a.metric("🔥 Năng lượng", f"{target['kcal']:.0f} kcal", border=True)
    b.metric("🥩 Đạm", f"{target['protein']:.0f} g", border=True)
    c.metric("🍚 Tinh bột", f"{target['carb']:.0f} g", border=True)
    a.metric("🥑 Chất béo", f"{target['fat']:.0f} g", border=True)
    b.metric("🥬 Chất xơ", f"{target['fiber']:.0f} g", border=True)
    c.metric("💧 Nước uống", f"{target['water'] / 1000:g} L", border=True)
    st.caption(
        f"Đường tự do dưới {target['sugar']:.0f} g · natri dưới {target['sodium']} mg (muối dưới 5 g) · "
        f"tổng nước kể cả trong thức ăn khoảng {target['water_total'] / 1000:g} L · "
        f"trung bình {target['kcal_per_meal']:.0f} kcal mỗi bữa ({target['meals']} bữa)."
    )
    for note in target["notes"]:
        st.warning(note, icon="⚠️")


def render_coach(profile: dict, target: dict, api_key: str):
    advice = targets.recommend(profile)
    with st.container(border=True):
        st.markdown("**🏋️ Huấn luyện viên gợi ý cho bạn**")
        chosen = f"Mục tiêu đang áp dụng: **{targets.GOALS[target['goal']].lower()}**, " \
                 f"chế độ **{targets.DIETS[target['diet']].lower()}**."
        st.markdown(chosen)
        if profile["goal"] == "auto" or profile["diet"] == "auto" or profile.get("new_to_calories"):
            st.markdown("\n".join(f"- {line}" for line in advice["reasons"]))
        st.markdown("**Tập luyện đi kèm**\n\n" +
                    "\n".join(f"- {line}" for line in targets.workout_plan(target["goal"])))
        if profile.get("new_to_calories"):
            st.markdown("**Bắt đầu từ đâu**\n\n" + "\n".join(f"- {line}" for line in targets.BEGINNER_STEPS))
        if st.button("Nhờ AI tư vấn kỹ hơn", icon="🤖", key="coach_btn",
                     help="Gửi hồ sơ của bạn cho Google Gemini."):
            if not api_key:
                st.info("Cần khóa Gemini API để dùng phần này.", icon="🔑")
            else:
                question = ("Hãy tư vấn cho mình như một huấn luyện viên: ăn một ngày mẫu với món Việt rẻ cho "
                            "sinh viên, lịch tập một tuần, và 3 điều nên làm trước tiên. Trả lời gọn.")
                try:
                    with st.spinner("Đang soạn lời khuyên…"):
                        st.session_state["coach_text"] = ai_client.chat(
                            ai_client.create_client(api_key), [{"role": "user", "text": question}],
                            targets.describe(profile, target))
                except ai_client.AIError:
                    st.error("AI chưa trả lời được. Đợi một chút rồi bấm lại.", icon="📡")
        if st.session_state.get("coach_text"):
            st.markdown(st.session_state["coach_text"])


def render_explain(profile: dict, target: dict):
    with st.expander("🧮 Các con số được tính thế nào"):
        sign = "+ 5" if profile["sex"] == "Nam" else "− 161"
        st.markdown(
            f"- BMI = cân nặng ÷ chiều cao² = **{target['bmi']:.1f}** ({targets.bmi_label(target['bmi'])}, "
            "ngưỡng châu Á)\n"
            f"- BMR (Mifflin-St Jeor) = 10×cân + 6,25×cao − 5×tuổi {sign} = **{target['bmr']:.0f} kcal**\n"
            f"- Tiêu hao cả ngày = BMR × {targets.ACTIVITY[profile['activity']][1]} = "
            f"**{target['tdee']:.0f} kcal**\n"
            f"- Mức theo mục tiêu = **{target['kcal']:.0f} kcal**\n"
            f"- Đạm = {target['per_kg']:.1f} g × cân nặng; 1 g đạm hoặc tinh bột = 4 kcal, 1 g béo = 9 kcal\n"
            "- Nguồn: Mifflin-St Jeor 1990; ISSN 2017; IOM; WHO; EFSA 2010; AHA/ACC/TOS 2013; "
            "Iraki 2019. Đây là ước lượng cho người khỏe mạnh, không phải chỉ định y khoa."
        )


def _restore(prefix: str):
    upload = st.session_state.get(f"{prefix}_backup")
    if upload is None:
        return
    try:
        data = storage.parse(upload.getvalue().decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        st.session_state[f"{prefix}_restore_error"] = True
        return
    session.switch_user(data)  # dữ liệu khôi phục được cấp mã mới
    session.persist()


def render_restore(prefix: str):
    st.file_uploader("Khôi phục từ file sao lưu (.json)", type=["json"], key=f"{prefix}_backup",
                     on_change=_restore, args=(prefix,))
    if st.session_state.pop(f"{prefix}_restore_error", False):
        st.error("File này không phải bản sao lưu của NutriLens.", icon="📄")


def _erase():
    code = st.session_state.get("code")
    if code:
        storage.delete(code)
    session.switch_user(storage.empty())
    st.session_state["skip_profile"] = False
    st.session_state["erase_sure"] = False


def _add_weight():
    kg = st.session_state.get("today_weight")
    if not kg:
        return
    data = session.user()
    today = tracker.today().isoformat()
    data["weights"] = [w for w in data["weights"] if w["date"] != today] + [{"date": today, "kg": kg}]
    data["profile"]["weight_kg"] = kg  # mức tham khảo tính lại theo cân mới
    session.persist()
    session.apply_to_sidebar()


def render(api_key: str):
    data = session.user()
    profile = data.get("profile")
    if st.session_state.pop("just_saved", False):
        st.success("Đã lưu hồ sơ.", icon="✅")
    if not profile:
        st.info("Chưa có hồ sơ. Điền bên dưới để có mức tham khảo riêng.", icon="👤")
        profile_form("tab")
        return
    target = session.target()
    st.subheader("🎯 Mức tham khảo mỗi ngày", anchor=False)
    render_targets(target)
    render_coach(profile, target, api_key)
    render_explain(profile, target)

    with st.expander("⚖️ Cập nhật cân nặng"):
        st.number_input("Cân nặng hôm nay (kg)", 30.0, 200.0, value=float(profile["weight_kg"]), step=0.1,
                        key="today_weight")
        st.button("Ghi cân nặng", key="weight_btn", on_click=_add_weight)
    with st.expander("✏️ Sửa hồ sơ"):
        profile_form("tab", profile)

    with st.expander("💾 Lần sau mở lại và sao lưu"):
        code = st.session_state.get("code")
        if code:
            st.markdown("**Đánh dấu (bookmark) trang này**: địa chỉ đã kèm mã hồ sơ của bạn. Mã hồ sơ:")
            st.code(code, language=None)
            st.caption("Ai có mã này đều xem được dữ liệu của bạn, đừng gửi cho người khác. "
                       "Máy chủ miễn phí có thể xóa dữ liệu khi khởi động lại, nên thỉnh thoảng tải bản sao lưu.")
        st.download_button("Tải bản sao lưu", storage.dump(data), "nutrilens_sao_luu.json", "application/json",
                           icon="⬇️", key="backup_btn", on_click="ignore")
        render_restore("tab")
    with st.expander("🗑️ Xóa toàn bộ dữ liệu"):
        sure = st.checkbox("Mình chắc chắn muốn xóa hồ sơ, nhật ký và tủ lạnh. Không lấy lại được.",
                           key="erase_sure")
        st.button("Xóa hết", key="erase_btn", disabled=not sure, on_click=_erase)
