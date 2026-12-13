"""Báo cáo ngày, tuần, tháng và nhận xét."""
import altair as alt
import pandas as pd
import streamlit as st

import ai_client
import session
import targets
import tracker


def summary_text(kind: str, summary: dict, target: dict) -> str:
    """Số liệu tóm tắt để gửi cho AI viết nhận xét."""
    average = summary["average"]
    foods = ", ".join(f"{name} ({n} lần)" for name, n in summary["foods"])
    return (
        f"Báo cáo {kind.lower()} từ {summary['start']:%d/%m} đến {summary['end']:%d/%m}, "
        f"ghi {summary['logged_days']}/{summary['days']} ngày.\n"
        "Trung bình mỗi ngày có ghi: "
        + ", ".join(f"{label} {average[key]:.0f} {unit}" for key, label, unit, _ in tracker.NUTRIENTS)
        + f", nước {summary['water_average']:.0f} ml.\n"
        f"Số bữa trung bình {summary['meals_per_day']:.1f}; ngày có bữa sáng {summary['days_with_breakfast']}; "
        f"ăn sau 21h: {summary['late_meals']} lần. Ăn nhiều nhất: {foods}."
    )


def render_chart(summary: dict, target: dict):
    data = pd.DataFrame(summary["kcal_by_day"])
    bars = alt.Chart(data).mark_bar(color="#43A047").encode(
        x=alt.X("Ngày:N", sort=None, title=None), y=alt.Y("kcal:Q", title="kcal"), tooltip=["Ngày", "kcal"])
    if target:
        line = alt.Chart(pd.DataFrame({"y": [target["kcal"]]})).mark_rule(color="#E65100", strokeDash=[6, 4])
        bars = bars + line.encode(y="y:Q")
        st.caption("Đường gạch cam là mức tham khảo mỗi ngày.")
    st.altair_chart(bars, use_container_width=True)


def render(api_key: str):
    data = session.user()
    target = session.target()
    a, b = st.columns(2)
    kind = a.radio("Báo cáo theo", ["Ngày", "Tuần", "Tháng"], horizontal=True, key="report_kind", index=1)
    st.session_state.setdefault("report_day", tracker.today())
    anchor = b.date_input("Chứa ngày", key="report_day", format="DD/MM/YYYY")
    start, end = tracker.period_range(kind, anchor)
    summary = tracker.summarize(data["diary"], data["water"], start, end)

    st.subheader(f"📈 {start:%d/%m} – {end:%d/%m/%Y}" if start != end else f"📈 Ngày {start:%d/%m/%Y}",
                 anchor=False)
    if summary["logged_days"]:
        a, b, c = st.columns(3)
        a.metric("Số ngày có ghi", f"{summary['logged_days']}/{summary['days']}", border=True)
        b.metric("Năng lượng TB/ngày", f"{summary['average']['kcal']:.0f} kcal", border=True)
        c.metric("Số bữa TB/ngày", f"{summary['meals_per_day']:.1f}", border=True)
        if kind != "Ngày":
            render_chart(summary, target)
        rows = []
        for key, label, unit, _ in tracker.NUTRIENTS:
            row = {"Chất": f"{label} ({unit})", "Trung bình/ngày": round(summary["average"][key])}
            if target:
                row["Tham khảo"] = round(target[key])
                row["Chênh lệch"] = round(summary["average"][key] - target[key])
            rows.append(row)
        st.dataframe(rows, hide_index=True, width="stretch")
        st.markdown("**🍽️ Thói quen**: "
                    + f"bữa sáng {summary['days_with_breakfast']} ngày · ăn sau 21h {summary['late_meals']} lần · "
                    + "ăn nhiều nhất: " + ", ".join(f"{name} ({n})" for name, n in summary["foods"]))

    with st.container(border=True):
        st.markdown("**📝 Nhận xét**")
        st.markdown("\n".join(f"- {line}" for line in tracker.remarks(summary, target)))
        cache = st.session_state.setdefault("ai_report", {})
        key = f"{kind}_{start}"
        if summary["logged_days"] and st.button(
                "Nhận xét bằng AI", icon="🤖", key="ai_report_btn",
                help="Gửi số liệu tổng hợp (và hồ sơ nếu có) cho Google Gemini."):
            if not api_key:
                st.info("Cần khóa Gemini API. Nhận xét ở trên vẫn dùng được.", icon="🔑")
            else:
                prompt = ("Hãy nhận xét báo cáo ăn uống sau: điểm tốt, điểm cần sửa, 3 việc cụ thể cho kỳ tới. "
                          "Gọn trong khoảng 150 chữ.\n\n" + summary_text(kind, summary, target))
                if target:
                    prompt += "\n\n" + targets.describe(data["profile"], target)
                try:
                    with st.spinner("Đang viết nhận xét…"):
                        cache[key] = ai_client.generate_text(ai_client.create_client(api_key), prompt)
                except ai_client.AIError:
                    st.error("AI chưa trả lời được. Đợi một chút rồi bấm lại.", icon="📡")
        if key in cache:
            st.markdown(cache[key])

    if len(data["weights"]) > 1:
        st.markdown("**⚖️ Cân nặng**")
        weights = sorted(data["weights"], key=lambda w: w["date"])
        st.line_chart(pd.DataFrame({"kg": [w["kg"] for w in weights]}, index=[w["date"] for w in weights]))
