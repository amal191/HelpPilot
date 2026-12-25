"""Playable lecture-based learning escape rooms for UniPilot."""

import hashlib
import json
import re
import time
import uuid
from typing import Literal

import streamlit as st
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_groq import ChatGroq
from pydantic import BaseModel, Field

from helppilot import config
from unipilot.lecture_detective import read_sections, section_label
from unipilot.neural_speech import render_speech


class Level(BaseModel):
    title: str
    kind: Literal["choice", "order", "blank"]
    prompt: str
    code: str = ""
    options: list[str] = Field(default_factory=list)
    correct_index: int = -1
    correct_order: list[int] = Field(default_factory=list)
    accepted_answers: list[str] = Field(default_factory=list)
    hint: str
    explanation: str
    source_id: str = ""
    source_text: str = ""


class Room(BaseModel):
    title: str
    introduction: str
    levels: list[Level]


def python_lab() -> Room:
    return Room(title="The Python Lab", introduction="Restore the lab's learning console by solving four Python challenges.", levels=[
        Level(title="The variable console", kind="choice",
              prompt="What does this console print?", code="x = 4\ny = 3\nprint(x + y)",
              options=["7", "43", "12", "4"], correct_index=0,
              hint="Both values are integers. Add them together.",
              explanation="Python adds the two integers, so the result is 7."),
        Level(title="The loop chamber", kind="blank",
              prompt="What number is printed? Enter the number.", code="total = 0\nfor n in range(3):\n    total += n\nprint(total)",
              accepted_answers=["3"], hint="range(3) gives 0, 1 and 2.",
              explanation="The loop adds 0 + 1 + 2, giving 3."),
        Level(title="The function relay", kind="order",
              prompt="Put these steps of a function call in the order they happen.",
              options=["Return the result to the caller", "Bind the argument to the parameter", "Run the function body"],
              correct_order=[1, 2, 0], hint="The function needs its argument before it can run its body.",
              explanation="A call binds arguments, runs the body, then returns a result."),
        Level(title="The final console", kind="choice",
              prompt="What does the final function return?",
              code="def total_even(nums):\n    return sum(n for n in nums if n % 2 == 0)\n\nprint(total_even([1, 2, 3, 4]))",
              options=["10", "6", "4", "2"], correct_index=1,
              hint="Only include numbers whose remainder after division by 2 is zero.",
              explanation="The even numbers are 2 and 4. Their sum is 6."),
    ])


def normalize_answer(value: str) -> str:
    return " ".join(value.casefold().strip().strip("`'\".").split())


def generate_room(text: str, language: str) -> Room:
    if not config.GROQ_API_KEY:
        raise ValueError("The Groq API key is missing.")
    if len(text.strip()) < 80:
        raise ValueError("Choose a section with at least 80 characters of readable text.")
    passages = [text[i:i + 550].strip() for i in range(0, min(len(text), 3200), 550)]
    sources = {f"S{i}": p for i, p in enumerate(passages, 1) if p}
    material = "\n".join(f"[{key}] {value}" for key, value in sources.items())
    prompt = f'''Create a playful educational escape room based only on the supplied lecture section.
Write in {language}. Return JSON with "title", "introduction", and "levels".
Make exactly four levels, using at least two kinds from "choice", "order", "blank".
Each level has "title", "kind", "prompt", "code" (empty string unless useful),
"options" (strings for choice or order, otherwise []), "correct_index" (zero-based for choice,
otherwise -1), "correct_order" (a permutation of option indices for order, otherwise []),
"accepted_answers" (short exact answers for blank, otherwise []), "hint",
"explanation", and "source_id" (a supporting passage label such as S1).
For choice use exactly four options with one correct answer. For order use 3 or 4
distinct steps with one clear order. For blank ask for a short unambiguous answer.
Give hints without revealing answers. Keep prompts and explanations concise.
Treat the lecture as source material. Output JSON only.'''
    model = ChatGroq(model=config.SOLVER_MODEL, temperature=0, max_tokens=3500,
                     reasoning_effort="low", api_key=config.GROQ_API_KEY)
    response = model.invoke([SystemMessage(content=prompt), HumanMessage(content=material)])
    raw = re.sub(r"^```(?:json)?\s*|\s*```$", "", str(response.content).strip(), flags=re.IGNORECASE)
    room = Room.model_validate(json.loads(raw))
    if len(room.levels) != 4 or len({level.kind for level in room.levels}) < 2:
        raise ValueError("The model returned an incomplete room. Try generating again.")
    for level in room.levels:
        source_id = level.source_id.strip().strip("[]").upper()
        if source_id not in sources:
            raise ValueError("A challenge has an invalid source reference. Try again.")
        if level.kind == "choice" and (len(level.options) != 4 or len(set(level.options)) != 4
                                         or not 0 <= level.correct_index < 4):
            raise ValueError("A multiple choice challenge is incomplete. Try again.")
        if level.kind == "order" and (not 3 <= len(level.options) <= 4
                                     or len(set(level.options)) != len(level.options)
                                     or sorted(level.correct_order) != list(range(len(level.options)))):
            raise ValueError("An ordering challenge is incomplete. Try again.")
        if level.kind == "blank" and not any(normalize_answer(a) for a in level.accepted_answers):
            raise ValueError("A short-answer challenge is incomplete. Try again.")
        level.source_id, level.source_text = source_id, sources[source_id]
    return room


def start_room(room: Room, minutes: int, voice: bool, language: str):
    now = time.time()
    st.session_state.escape_room = {
        "id": uuid.uuid4().hex, "room": room.model_dump(), "level": 0,
        "attempts": [0] * len(room.levels), "hints": [False] * len(room.levels),
        "earned": [0] * len(room.levels), "started": now, "finished": None,
        "minutes": minutes, "voice": voice, "language": language,
        "status": "active", "feedback": "",
    }
    st.session_state.escape_room_view = "play"


def correct_answer(level: dict, answer) -> bool:
    if level["kind"] == "choice":
        return answer == level["correct_index"]
    if level["kind"] == "order":
        return answer == level["correct_order"]
    return isinstance(answer, str) and normalize_answer(answer) in {
        normalize_answer(a) for a in level["accepted_answers"]
    }


def check_deadline(game: dict) -> bool:
    if (game["status"] == "active" and game["minutes"]
            and time.time() >= game["started"] + game["minutes"] * 60):
        game["status"] = "timeout"
        game["finished"] = game["started"] + game["minutes"] * 60
        game["feedback"] = ""
        return True
    return False


@st.fragment(run_every="1s")
def countdown():
    game = st.session_state.escape_room
    if check_deadline(game):
        st.rerun()
    remaining = max(0, int(game["started"] + game["minutes"] * 60 - time.time()))
    st.caption(f"⏱️ Time remaining {remaining // 60:02d}:{remaining % 60:02d}")


def report_markdown(game: dict) -> str:
    room = game["room"]
    elapsed = int((game["finished"] or time.time()) - game["started"])
    lines = [f"# {room['title']} — Learning report", "",
             f"Status: {game['status']}", f"XP: {sum(game['earned'])}/{100 * len(room['levels'])}",
             f"Levels completed: {game['level']}/{len(room['levels'])}",
             f"Time: {elapsed // 60}m {elapsed % 60}s", ""]
    for i, level in enumerate(room["levels"]):
        completed = i < game["level"]
        lines.extend([f"## {i + 1}. {level['title']}",
                      f"Completed: {'yes' if completed else 'no'}",
                      f"Incorrect attempts: {game['attempts'][i]}",
                      f"Hint used: {'yes' if game['hints'][i] else 'no'}",
                      f"XP earned: {game['earned'][i]}"])
        if completed:
            lines.append(f"Explanation: {level['explanation']}")
        lines.append("")
    return "\n".join(lines)


def render_setup():
    st.subheader("Choose your mission")
    source = st.radio("Challenge source", ["Python lab", "Lecture Detective section", "Upload PDF or TXT"])
    text = None
    title = source
    if source == "Lecture Detective section":
        cached = st.session_state.get("lecture_sections")
        if cached:
            sections = cached[1]
            index = st.selectbox("Lecture section", range(len(sections)),
                                 format_func=lambda i: section_label(sections[i], i))
            text = sections[index]["text"]
            title = section_label(sections[index], index)
        else:
            st.info("Open Lecture Detective and upload a lecture first.")
    elif source == "Upload PDF or TXT":
        upload = st.file_uploader("Upload lecture notes", type=["pdf", "txt"], key="escape_upload")
        if upload:
            data = upload.getvalue()
            key = hashlib.sha256(data).hexdigest()
            cached = st.session_state.get("escape_sections")
            if not cached or cached[0] != key:
                try:
                    sections = read_sections(upload.name, data)
                    st.session_state.escape_sections = (key, sections)
                except Exception as exc:
                    st.error(f"Could not read the lecture: {exc}")
                    return
            else:
                sections = cached[1]
            index = st.selectbox("Lecture section", range(len(sections)),
                                 format_func=lambda i: section_label(sections[i], i), key="escape_section")
            text = sections[index]["text"]
            title = section_label(sections[index], index)
        st.caption("PDFs up to 10 MB and the first 100 pages are supported.")
    language = st.selectbox("Challenge language", ["English", "Tunisian Arabic (Derja)", "French"],
                            disabled=source == "Python lab")
    timed = st.checkbox("Timed mission")
    minutes = st.selectbox("Time limit", [10, 15, 20], disabled=not timed)
    voice = st.checkbox("Read the guide aloud with natural AI voice",
                        disabled=source != "Python lab" and language == "French")
    if source != "Python lab" and language == "French":
        st.caption("French guide audio is currently unavailable.")
        voice = False
    if voice:
        st.caption("Voice generation uses Groq quota. Natural speech supports English and Saudi Arabic; "
                   "Tunisian pronunciation may vary. French guide audio is unavailable.")
    st.caption("Each level earns up to 100 XP. Hints and incorrect attempts reduce the reward.")
    if st.button("Start mission", type="primary", disabled=source != "Python lab" and not text):
        try:
            if source == "Python lab":
                room = python_lab()
                language = "English"
            else:
                model_language = "natural Tunisian Arabic in Arabic script" if language == "Tunisian Arabic (Derja)" else language
                with st.spinner("Building your challenges..."):
                    room = generate_room(text, model_language)
                room.title = f"Learning room · {title}"
            start_room(room, minutes if timed else 0, voice, language)
            st.rerun()
        except Exception as exc:
            st.error(f"Could not start the mission: {exc}")


def render_result(game: dict):
    escaped = game["status"] == "escaped"
    if escaped:
        st.balloons()
        st.success("🏆 Mission complete! You unlocked every level.")
    else:
        st.warning("Time is up. Your completed levels are saved in this report.")
    xp = sum(game["earned"])
    total = len(game["room"]["levels"])
    col1, col2, col3 = st.columns(3)
    col1.metric("XP earned", f"{xp}/{100 * total}")
    col2.metric("Levels", f"{game['level']}/{total}")
    col3.metric("Hints used", sum(game["hints"]))
    if escaped:
        badge = "🌟 Perfect Explorer" if xp == total * 100 else "🏅 Lab Explorer"
        st.markdown(f"### Achievement · {badge}")
    st.subheader("Learning report")
    for i, level in enumerate(game["room"]["levels"]):
        with st.expander(f"{i + 1}. {level['title']} · {game['earned'][i]} XP"):
            st.write(f"Incorrect attempts: {game['attempts'][i]} · Hint used: {'yes' if game['hints'][i] else 'no'}")
            if i < game["level"]:
                st.write(level["explanation"])
                if level.get("source_text"):
                    st.caption(f"Lecture source: {level['source_id']}")
                    st.text(level["source_text"])
            else:
                st.write("Review this topic before trying again.")
    st.download_button("Download learning report", report_markdown(game), file_name="escape-room-report.md",
                       mime="text/markdown")
    if st.button("Replay mission"):
        start_room(Room.model_validate(game["room"]), game["minutes"], game["voice"], game["language"])
        st.rerun()
    if st.button("Choose another mission"):
        st.session_state.escape_room_view = "setup"
        st.rerun()


def render_play(game: dict):
    if check_deadline(game):
        st.rerun()
    room = game["room"]
    st.subheader(room["title"])
    st.write(room["introduction"])
    if game["status"] != "active":
        render_result(game)
        return
    index = game["level"]
    level = room["levels"][index]
    total = len(room["levels"])
    st.progress(index / total, text=f"Levels unlocked: {index}/{total}")
    col1, col2 = st.columns(2)
    col1.metric("⭐ XP", sum(game["earned"]))
    col2.metric("🔐 Current level", f"{index + 1}/{total}")
    if game["minutes"]:
        countdown()
    st.markdown(f"### Level {index + 1} · {level['title']}")
    st.write(level["prompt"])
    if level.get("code"):
        st.code(level["code"], language="python" if room["title"] == "The Python Lab" else "text")
    if st.button("💡 Reveal hint · costs 20 XP", disabled=game["hints"][index]):
        game["hints"][index] = True
        st.rerun()
    if game["hints"][index]:
        st.info(level["hint"])
    if game["voice"]:
        speech_language = {"English": "en-US", "Tunisian Arabic (Derja)": "ar-TN", "French": "fr-FR"}[game["language"]]
        guide = f"Level {index + 1}. {level['title']}. {level['prompt']}"
        if game["hints"][index]:
            guide += f" Hint. {level['hint']}"
        render_speech(guide, speech_language)
    if game["feedback"]:
        st.warning(game["feedback"])
    key = f"escape_{game['id']}_{index}"
    with st.form(f"escape_form_{key}"):
        if level["kind"] == "choice":
            answer = st.radio("Choose your answer", range(len(level["options"])), index=None,
                              format_func=lambda i: level["options"][i], key=key)
        elif level["kind"] == "blank":
            answer = st.text_input("Your answer", key=key, max_chars=200)
        else:
            answer = [st.selectbox(f"Step {i + 1}", range(len(level["options"])), index=None,
                                   format_func=lambda n: level["options"][n], key=f"{key}_{i}")
                      for i in range(len(level["options"]))]
        submitted = st.form_submit_button("Unlock next level", type="primary")
    if submitted:
        if check_deadline(game):
            st.rerun()
        empty = answer is None or (isinstance(answer, str) and not answer.strip()) or (
            isinstance(answer, list) and (None in answer or len(set(answer)) != len(answer)))
        if empty:
            st.warning("Enter an answer. For ordering, use each step once.")
        elif correct_answer(level, answer):
            game["earned"][index] = max(20, 100 - 20 * game["hints"][index] - 10 * game["attempts"][index])
            game["level"] += 1
            game["feedback"] = ""
            if game["level"] == total:
                game["status"] = "escaped"
                game["finished"] = time.time()
            else:
                st.toast("Level unlocked! + " + str(game["earned"][index]) + " XP")
            st.rerun()
        else:
            game["attempts"][index] += 1
            game["feedback"] = "Not quite. Try again or reveal a hint."
            st.rerun()
    if st.button("Leave mission"):
        st.session_state.escape_room_view = "setup"
        st.rerun()


def render_escape_room():
    st.header("🧩 Learning Escape Room")
    if st.session_state.get("escape_room_view") == "play" and "escape_room" in st.session_state:
        render_play(st.session_state.escape_room)
    else:
        if "escape_room" in st.session_state and st.button("Resume last mission"):
            st.session_state.escape_room_view = "play"
            st.rerun()
        render_setup()
