"""UniPilot student workspace."""

import uuid

import streamlit as st

from unipilot import portal_ui
from unipilot.graph import chat
from unipilot.study_quiz import render_study_quiz
from unipilot.lecture_detective import render_lecture_detective
from unipilot.voice_tutor import render_voice_tutor
from unipilot.escape_room import render_escape_room
from unipilot.study_room import render_study_room
from unipilot.learning_journey import render_journey
from unipilot import learning_store
from unipilot.seed import seed_university_db
from unipilot.university_db import init_university_db
from unipilot.university_tools import authenticated_student, create_support_ticket

st.set_page_config(page_title="UniPilot", page_icon="🎓", layout="wide")
portal_ui.apply_styles()


@st.cache_resource
def initialize_portal():
    init_university_db()
    if not learning_store.students():
        seed_university_db()


initialize_portal()
for key, value in {
    "student_id": "STU001", "thread_id": uuid.uuid4().hex,
    "messages": [], "portal_page": "home",
}.items():
    if key not in st.session_state:
        st.session_state[key] = value

SERVICE_PROMPTS = {
    "profile": "Show me my student profile",
    "courses": "Show me my courses",
    "tickets": "Show me my tickets",
}
TOOLS = {
    "journey": render_journey,
    "study": render_study_room,
    "voice": render_voice_tutor,
    "lecture": render_lecture_detective,
    "quiz": render_study_quiz,
    "escape": render_escape_room,
}


def navigate(page, prompt=None):
    if page in SERVICE_PROMPTS:
        prompt = SERVICE_PROMPTS[page]
        page = "chat"
    st.session_state.portal_page = page
    if prompt:
        st.session_state.pending_prompt = prompt


def new_conversation():
    st.session_state.messages = []
    st.session_state.thread_id = uuid.uuid4().hex
    st.session_state.pop("pending_prompt", None)
    navigate("chat")


def change_student():
    st.session_state.student_id = st.session_state.demo_student_select
    st.session_state.thread_id = uuid.uuid4().hex
    st.session_state.messages = []
    for key in ("pending_prompt", "learning_journey", "study_room_active",
                "voice_tutor_history", "voice_tutor_draft", "study_quiz"):
        st.session_state.pop(key, None)
    navigate("home")


@st.cache_data(ttl=30)
def cached_setup():
    return learning_store.setup_status()


def nav_button(label, page):
    active = st.session_state.portal_page == page
    st.button(label, key=f"nav_{page}", use_container_width=True,
              type="primary" if active else "secondary", on_click=navigate, args=(page,))


with st.sidebar:
    portal_ui.brand()
    students = learning_store.students()
    if students:
        names = {s["student_id"]: f"{s['first_name']} {s['last_name']}" for s in students}
        ids = list(names)
        if st.session_state.student_id not in ids:
            st.session_state.student_id = ids[0]
        st.selectbox("Demo student", ids, index=ids.index(st.session_state.student_id),
                     format_func=lambda i: names[i], key="demo_student_select", on_change=change_student)
    st.markdown('<div class="up-nav-label">WORKSPACE</div>', unsafe_allow_html=True)
    nav_button("🏠 Learning hub", "home")
    nav_button("💬 Ask UniPilot", "chat")
    st.markdown('<div class="up-nav-label">LEARNING TOOLS</div>', unsafe_allow_html=True)
    for route, icon, title, _, _ in portal_ui.TOOLS:
        nav_button(f"{icon} {title}", route)
    st.markdown('<div class="up-nav-label">STUDENT SERVICES</div>', unsafe_allow_html=True)
    for label, route in (("👤 My profile", "profile"), ("📚 My courses", "courses"),
                         ("🎫 My tickets", "tickets"), ("✍️ Create ticket", "ticket")):
        nav_button(label, route)
    st.divider()
    st.button("＋ New conversation", use_container_width=True, on_click=new_conversation)
    with st.expander("Workspace setup"):
        status = cached_setup()
        st.write(f"Demo students · {status['students']}")
        st.write("Groq key · " + ("configured" if status["groq"] else "missing"))
        st.write(f"Indexed handbook chunks · {status['indexed_chunks']}")
        if not status["indexed_chunks"]:
            st.caption("Index the demo handbook to enable document retrieval.")
        if st.button("Index university documents"):
            try:
                from unipilot.knowledge import ingest_documents
                with st.spinner("Indexing documents..."):
                    count = ingest_documents()
                cached_setup.clear()
                st.success(f"Indexed {count} new chunks.")
            except Exception as exc:
                st.error(f"Indexing failed: {exc}")


def ticket_page():
    portal_ui.page_title("Create a support ticket", "Student services")
    st.caption("Tell the university support team what you need.")
    with st.container(border=True):
        with st.form("create_ticket_form"):
            category = st.selectbox("Category", ["technical", "academic", "administrative"])
            subject = st.text_input("Subject", max_chars=200, placeholder="Briefly name the issue")
            description = st.text_area("Description", max_chars=5000, placeholder="Describe what happened")
            submitted = st.form_submit_button("Submit ticket", type="primary")
    if submitted:
        if not subject.strip() or not description.strip():
            st.warning("Please enter a subject and description.")
            return
        try:
            with st.spinner("Creating your ticket..."):
                with authenticated_student(st.session_state.student_id):
                    result = create_support_ticket.invoke({
                        "category": category, "subject": subject, "description": description,
                    })
            st.session_state.messages.extend([
                {"role": "user", "content": f"Create a {category} ticket: {subject}"},
                {"role": "assistant", "content": result},
            ])
            navigate("chat")
            st.rerun()
        except Exception as exc:
            st.error(f"Could not create the ticket: {exc}")


def chat_page():
    portal_ui.page_title("Ask UniPilot", "AI assistant")
    if not st.session_state.messages:
        st.caption("Ask about a lesson, your courses or university services.")
        st.markdown("**Try a question**")
        for index, prompt in enumerate((
            "Explain recursion with a simple example",
            "Show me my courses",
            "Show me my tickets",
        )):
            st.button(prompt + " →", key=f"suggest_{index}", use_container_width=True,
                      on_click=navigate, args=("chat", prompt))
    for message in st.session_state.messages:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])
    typed = st.chat_input("Ask UniPilot anything...")
    prompt = st.session_state.pop("pending_prompt", None) or typed
    if prompt:
        st.session_state.messages.append({"role": "user", "content": prompt})
        with st.chat_message("user"):
            st.markdown(prompt)
        with st.chat_message("assistant"):
            try:
                with st.spinner("UniPilot is thinking..."):
                    response = chat(student_id=st.session_state.student_id, message=prompt,
                                    thread_id=st.session_state.thread_id)
                st.markdown(response)
                st.session_state.messages.append({"role": "assistant", "content": response})
            except Exception as exc:
                st.error(f"Could not complete the request: {exc}")


page = st.session_state.portal_page
if page == "home":
    status = cached_setup()
    st.caption("Workspace setup · " + ("Groq key configured" if status["groq"] else "Groq key missing")
               + " · " + (f"{status['indexed_chunks']} indexed chunks" if status["indexed_chunks"]
                          else "Document index not ready") + " · Details in sidebar")
    portal_ui.dashboard(navigate)
elif page == "chat":
    chat_page()
elif page == "ticket":
    ticket_page()
elif page in TOOLS:
    st.button("← Learning hub", on_click=navigate, args=("home",), key="back_home")
    TOOLS[page]()
else:
    navigate("home")
    st.rerun()
