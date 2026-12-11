
import streamlit as st
from unipilot.graph import chat

st.set_page_config(
    page_title="UniPilot",
    page_icon="🎓",
    layout="wide",
)

st.title("🎓 UniPilot")
st.caption("Your intelligent university assistant")

# Demo authentication — replace with real university login later.
if "student_id" not in st.session_state:
    st.session_state.student_id = "STU001"

if "thread_id" not in st.session_state:
    st.session_state.thread_id = "student_session_1"

if "messages" not in st.session_state:
    st.session_state.messages = []

with st.sidebar:
    st.header("Student Portal")
    st.success(f"Authenticated: {st.session_state.student_id}")
    st.caption("UniPilot Student Assistant")

    if st.button("New conversation"):
        st.session_state.messages = []
        st.session_state.thread_id = (
            f"session_{len(st.session_state.messages)}_new"
        )
        st.rerun()

    st.divider()
    st.markdown("**Available services**")
    st.write("👤 Student profile")
    st.write("📚 My courses")
    st.write("🎫 Support tickets")

for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])

prompt = st.chat_input("Ask UniPilot anything...")

if prompt:
    st.session_state.messages.append(
        {"role": "user", "content": prompt}
    )

    with st.chat_message("user"):
        st.markdown(prompt)

    with st.chat_message("assistant"):
        with st.spinner("UniPilot is thinking..."):
            try:
                response = chat(
                    student_id=st.session_state.student_id,
                    message=prompt,
                    thread_id=st.session_state.thread_id,
                )
                st.markdown(response)

                st.session_state.messages.append(
                    {"role": "assistant", "content": response}
                )

            except Exception as e:
                st.error(f"Something went wrong: {e}")
