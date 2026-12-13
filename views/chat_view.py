"""Trò chuyện với trợ lý dinh dưỡng AI."""
import streamlit as st

import ai_client
import session
import targets
import tracker

SUGGESTIONS = [
    "Calo là gì, mình nên bắt đầu từ đâu?",
    "Bữa sáng rẻ mà đủ đạm cho sinh viên?",
    "Hôm nay mình ăn vậy đã ổn chưa?",
]


def context() -> str:
    """Hồ sơ và bữa ăn hôm nay, chỉ gửi khi người dùng bật công tắc."""
    data = session.user()
    lines = []
    if data.get("profile"):
        lines.append(targets.describe(data["profile"], session.target()))
    today = tracker.today()
    entries = tracker.between(data["diary"], today, today)
    if entries:
        eaten = tracker.totals(entries)
        lines.append("Đã ăn hôm nay: " + "; ".join(f"{e['meal']}: {e['name']}" for e in entries))
        lines.append(f"Tổng hôm nay: {eaten['kcal']:.0f} kcal, đạm {eaten['protein']:.0f} g.")
    else:
        lines.append("Hôm nay chưa ghi món nào.")
    return "\n".join(lines)


def _ask(question: str):
    st.session_state.setdefault("chat", []).append({"role": "user", "text": question})


def _clear():
    st.session_state["chat"] = []


def render(api_key: str):
    st.subheader("💬 Trợ lý dinh dưỡng AI", anchor=False)
    st.caption("AI có thể sai và không phải bác sĩ. Đừng gửi thông tin nhận dạng như họ tên, số điện thoại. "
               "Với gói miễn phí, Google có thể dùng nội dung gửi lên để cải thiện dịch vụ.")
    share = st.toggle("Cho trợ lý xem hồ sơ và bữa ăn hôm nay để trả lời sát hơn", key="chat_share")
    history = st.session_state.setdefault("chat", [])
    box = st.container()
    if not history:
        for index, question in enumerate(SUGGESTIONS):
            st.button(question, key=f"suggest_q{index}", on_click=_ask, args=(question,))
    prompt = st.chat_input("Hỏi về ăn uống, tập luyện…", key="chat_input")
    if prompt:
        _ask(prompt)

    if history and history[-1]["role"] == "user":  # còn câu chưa trả lời
        if not api_key:
            history.append({"role": "assistant", "text": "Mình chưa được cài khóa Gemini API nên chưa trả lời "
                                                         "được. Xem cách thêm khóa trong README."})
        else:
            try:
                with st.spinner("Đang trả lời…"):
                    answer = ai_client.chat(ai_client.create_client(api_key), history,
                                            context() if share else "")
                history.append({"role": "assistant", "text": answer})
            except ai_client.QuotaError:
                history.append({"role": "assistant", "text": "Đã hết lượt gọi miễn phí. Đợi một lúc rồi hỏi lại."})
            except ai_client.AIError:
                history.append({"role": "assistant", "text": "Mình chưa kết nối được. Bạn hỏi lại sau nhé."})

    with box:
        for message in history:
            with st.chat_message(message["role"]):
                st.markdown(message["text"])
    if history:
        st.button("Xóa cuộc trò chuyện", icon="🧹", key="chat_clear", on_click=_clear)
