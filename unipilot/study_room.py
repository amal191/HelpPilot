"""Collaborative study room and interactive whiteboard for UniPilot."""

from pathlib import Path
import base64

import streamlit as st
import streamlit.components.v1 as components

from unipilot import study_room_ai as ai
from unipilot import study_room_store as store

whiteboard = components.declare_component(
    "unipilot_whiteboard", path=str(Path(__file__).parent / "whiteboard_frontend")
)

EXAMPLE = {
    "title": "Recursion in Python",
    "nodes": [
        {"id": "call", "label": "Call function"},
        {"id": "check", "label": "Check base case"},
        {"id": "return", "label": "Return result"},
        {"id": "again", "label": "Call on smaller input"},
    ],
    "edges": [
        {"source": "call", "target": "check", "label": ""},
        {"source": "check", "target": "return", "label": "Yes"},
        {"source": "check", "target": "again", "label": "No"},
        {"source": "again", "target": "call", "label": "Repeat"},
    ],
    "strokes": [],
}


def enter(code, name):
    st.session_state.study_room_active = {"code": code, "name": name}
    st.session_state.pop("study_room_last_event", None)
    st.session_state.pop("study_room_notice", None)
    st.rerun()


def room_picker():
    create, join = st.tabs(["Create a room", "Join a room"])
    with create:
        with st.form("study_room_create"):
            name = st.text_input("Your display name", value="Student", max_chars=40)
            topic = st.text_input("Study topic", value="Recursion in Python", max_chars=150)
            language = st.selectbox("Tutor language", ["English", "Français", "تونسي"])
            submitted = st.form_submit_button("Create study room", type="primary")
        if submitted:
            if not name.strip() or not topic.strip():
                st.warning("Enter your name and a study topic.")
            else:
                enter(store.create_room(topic.strip(), language), name.strip())
    with join:
        with st.form("study_room_join"):
            name = st.text_input("Your display name", value="Student", max_chars=40, key="join_name")
            code = st.text_input("Room code", max_chars=8).strip().upper()
            submitted = st.form_submit_button("Join study room", type="primary")
        if submitted:
            if not name.strip() or not store.get_room(code):
                st.warning("Enter a display name and an existing room code.")
            else:
                enter(code, name.strip())


@st.fragment(run_every="3s")
def shared_room(code, name):
    room = store.get_room(code)
    if not room:
        st.warning("This room is unavailable.")
        return
    st.subheader("Interactive whiteboard")
    notice = st.session_state.pop("study_room_notice", None)
    if notice:
        st.warning(notice)
    event = whiteboard(
        board=room["board"], revision=room["revision"], room=code,
        key=f"study_board_{code}", default=None,
    )
    if event and event.get("nonce") != st.session_state.get("study_room_last_event"):
        st.session_state.study_room_last_event = event.get("nonce")
        if event.get("action") == "snapshot":
            st.session_state[f"board_snapshot_{code}"] = event["image"]
            st.rerun()
        if not store.save_board(code, event["base_revision"], event["board"]):
            st.session_state.study_room_notice = "Someone updated the board first. The latest shared version is shown."
        st.rerun()
    st.caption("Draw on the board, then select Share board to publish. Other participants see updates automatically.")
    st.subheader("Room discussion")
    messages = store.get_messages(code)
    if not messages:
        st.caption("Start the discussion with a question or an idea.")
    for message in messages:
        role = "assistant" if message["kind"] == "tutor" else "user"
        with st.chat_message(role):
            st.text(message["author"])
            st.text(message["body"])
    with st.form(f"study_message_{code}", clear_on_submit=True):
        body = st.text_input("Message the room", max_chars=1000)
        send = st.form_submit_button("Post message")
    if send and body.strip():
        store.post_message(code, name, "student", body.strip())
        st.rerun()


def render_study_room():
    st.header("🧑‍🏫 AI Study Room")
    st.caption("Study together with a shared whiteboard, discussion and an AI facilitator.")
    st.info("Local demo rooms are shared by browser sessions using the same running app. Use demo names and study material.")
    active = st.session_state.get("study_room_active")
    if not active:
        room_picker()
        return
    code, name = active["code"], active["name"]
    room = store.get_room(code)
    if not room:
        st.session_state.pop("study_room_active", None)
        st.rerun()
    st.subheader(room["topic"])
    st.caption(f"Studying as {name} · Tutor language {room['language']}")
    st.code(code, language=None)
    st.caption("Share this room code with another browser session on the same app.")
    if st.button("Leave room"):
        st.session_state.pop("study_room_active", None)
        st.rerun()
    with st.expander("Ask the AI tutor", expanded=True):
        st.caption("Requests send the room topic, recent discussion and shared diagram text to Groq.")
        snapshot = st.session_state.get(f"board_snapshot_{code}")
        if snapshot:
            st.image(base64.b64decode(snapshot.split(",", 1)[1]), caption="Captured whiteboard")
            st.caption("Asking with this snapshot sends the image to Groq's vision model.")
            if st.button("Remove snapshot"):
                st.session_state.pop(f"board_snapshot_{code}", None)
                st.rerun()
        with st.form(f"study_ai_{code}"):
            question = st.text_input("Question for the facilitator", max_chars=600)
            ask = st.form_submit_button("Ask AI facilitator", type="primary")
        if ask and question.strip():
            try:
                with st.spinner("Preparing a helpful explanation..."):
                    answer = (ai.read_drawing(room, question.strip(), snapshot) if snapshot else
                              ai.facilitate(room, store.get_messages(code), question.strip()))
                store.post_message(code, name, "student", question.strip())
                store.post_message(code, "UniPilot Tutor", "tutor", answer)
                st.rerun()
            except Exception as exc:
                st.error(f"Could not get a tutor response: {exc}")
    with st.expander("Ask the tutor to draw a diagram"):
        st.caption("Generating a diagram replaces the current board, including its drawings.")
        with st.form(f"study_draw_{code}"):
            request = st.text_input("What should the diagram explain?", value=room["topic"], max_chars=400)
            generate = st.form_submit_button("Generate AI diagram", type="primary")
        if generate and request.strip():
            try:
                with st.spinner("Drawing the concept map..."):
                    board = ai.make_diagram(room["topic"], room["language"], request.strip(), store.get_messages(code))
                if store.save_board(code, room["revision"], board):
                    st.rerun()
                else:
                    st.warning("The board changed while the diagram was being generated. Please try again.")
            except Exception as exc:
                st.error(f"Could not generate the diagram: {exc}")
        if st.button("Load recursion example · replaces board", key=f"study_example_{code}"):
            if store.save_board(code, room["revision"], EXAMPLE):
                st.rerun()
            else:
                st.warning("The board changed. Please try again.")
    shared_room(code, name)
