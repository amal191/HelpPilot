"""Guided lecture → tutor → practice → study-room workflow."""

import time
import uuid

import streamlit as st

from unipilot import learning_store as store, university_db, study_room_store
from unipilot.learning_practice import grade, recommendation
from unipilot.lecture_detective import read_sections, section_label, analyze_section
from unipilot.study_quiz import generate_quiz
from unipilot.voice_tutor import tutor_answer


def state():
    return st.session_state.setdefault("learning_journey", {})


def use_section(name, section, report=None):
    st.session_state.learning_journey = {
        "name": name, "text": section["text"], "report": report,
    }


def go_to_stage(stage):
    st.session_state.journey_stage = stage


def timed(student, kind, topic, operation):
    start = time.perf_counter()
    result = operation()
    elapsed = round(time.perf_counter() - start, 2)
    store.record(student, kind, topic, {"seconds": elapsed})
    return result


def dashboard():
    student = st.session_state.student_id
    profile = university_db.get_student(student)
    courses = university_db.get_student_enrollments(student)
    events = store.activity(student)
    stats = store.quiz_stats(student)
    total, correct = stats["total"], stats["correct"]
    st.subheader(f"Welcome, {profile['first_name']}" if profile else "Welcome to your workspace")
    metrics = [
        ("Enrolled courses", sum(c["status"] == "enrolled" for c in courses)),
        ("Quizzes completed", stats["attempts"]),
        ("Practice accuracy", f"{correct / total:.0%}" if total else "—"),
    ]
    st.markdown('<div class="up-stats">' + "".join(
        f'<div class="up-stat"><strong>{value}</strong><span>{label}</span></div>'
        for label, value in metrics) + '</div>', unsafe_allow_html=True)
    if courses:
        with st.expander("My courses"):
            for course in courses:
                st.write(f"{course['course_title']} · {course['status']}")
    if events:
        with st.expander("Recent learning activity"):
            for event in events[:8]:
                st.write(f"{event['kind'].replace('_', ' ').title()} · {event['topic']} · {event['created_at']}")
    else:
        st.caption("Complete a learning activity to see your progress here.")


def render_journey():
    student = st.session_state.student_id
    data = state()
    st.header("Learning Journey")
    st.caption("Move from a lecture to an explanation, practice and a shared study room.")
    stages = ["1 · Lecture", "2 · Tutor", "3 · Practice", "4 · Study room"]
    step = st.radio("Journey stage", stages, horizontal=True, key="journey_stage")
    if step == stages[0]:
        upload = st.file_uploader("Upload lecture PDF or TXT", type=["pdf", "txt"], key="journey_upload")
        if not upload and st.button("Use sample lesson"):
            sample = ("A recursive function solves a problem by calling itself on a smaller input. "
                      "A base case stops the calls. For example, factorial(0) is 1, and "
                      "factorial(n) is n multiplied by factorial(n-1) for positive n. "
                      "Each call must move toward the base case to terminate.")
            use_section("Sample lesson · Recursion", {"text": sample})
            data = state()
        if upload:
            import hashlib

            digest = hashlib.sha256(upload.getvalue()).hexdigest()
            try:
                if data.get("digest") != digest:
                    sections = read_sections(upload.name, upload.getvalue())
                    use_section(upload.name, sections[0])
                    data = state()
                    data.update(digest=digest, sections=sections)
                sections = data["sections"]
                index = st.selectbox("Section", range(len(sections)),
                                     format_func=lambda i: section_label(sections[i], i), key=f"journey_section_{digest}")
                if data.get("index", 0) != index:
                    sections = data["sections"]
                    use_section(upload.name, sections[index])
                    data = state()
                    data.update(digest=digest, sections=sections, index=index)
            except Exception as exc:
                st.error(f"Could not analyze the lecture: {exc}")
        if data.get("text"):
            st.caption(data["name"])
            with st.expander("Read selected section"):
                st.write(data["text"])
            if st.button("Analyze selected section", type="primary"):
                try:
                    with st.spinner("Analyzing lecture..."):
                        report = timed(student, "lecture_analyzed", data["name"],
                                       lambda: analyze_section(data["text"], "Same as lecture"))
                    data["report"] = report.model_dump()
                except Exception as exc:
                    st.error(f"Could not analyze the lecture: {exc}")
        if data.get("report"):
            st.write(data["report"]["summary"])
            st.write([c["term"] for c in data["report"]["concepts"]])
        if data.get("text"):
            st.button("Next · Tutor", on_click=go_to_stage, args=("2 · Tutor",))
    elif step == stages[1]:
        if not data.get("text"):
            st.info("Choose a lecture section first.")
            return
        concepts = [c["term"] for c in (data.get("report") or {}).get("concepts", [])]
        topic = st.selectbox("Focus concept", concepts or [data["name"]])
        language = st.selectbox("Tutor language", ["Tunisian Arabic (Derja)", "French", "English"])
        data["focus"] = topic
        data["language"] = language
        import hashlib
        focus_key = hashlib.sha256((topic + "|" + language).encode()).hexdigest()[:16]
        question = st.text_input("What would you like explained?", value=f"Explain {topic} with an example.",
                                 key=f"journey_question_{focus_key}")
        signature = (topic, language, question.strip())
        if st.button("Get tutor explanation", type="primary") and question.strip():
            try:
                with st.spinner("Preparing explanation..."):
                    reply = timed(student, "tutor_used", topic, lambda: tutor_answer(
                        question + "\nLecture context:\n" + data["text"][:3200], language, []))
                data["explanation"] = reply.answer
                data["explanation_signature"] = signature
                data.pop("play_audio", None)
                data["focus"] = topic
                data["speech_language"] = reply.speech_language
            except Exception as exc:
                st.error(f"Could not explain the concept: {exc}")
        if data.get("explanation") and data.get("explanation_signature") == signature:
            st.write(data["explanation"])
            if st.button("Play natural voice"):
                from unipilot.neural_speech import render_speech
                data["play_audio"] = True
            if data.get("play_audio"):
                render_speech(data["explanation"], data.get("speech_language", "en-US"))
            st.button("Next · Practice", on_click=go_to_stage, args=("3 · Practice",))
    elif step == stages[2]:
        if not data.get("text"):
            st.info("Choose a lecture section first.")
            return
        if st.button("Generate practice quiz", type="primary"):
            try:
                with st.spinner("Creating questions..."):
                    quiz = timed(student, "quiz_generated", data["name"],
                                 lambda: generate_quiz(data["text"], 3))
                data["quiz"] = quiz.model_dump()
                data["quiz_id"] = uuid.uuid4().hex
                data.pop("graded", None)
            except Exception as exc:
                st.error(f"Could not generate the quiz: {exc}")
        if data.get("quiz"):
            questions = data["quiz"]["questions"]
            if not data.get("graded"):
                with st.form(f"journey_quiz_{data['quiz_id']}"):
                    answers = [st.radio(q["question"], q["options"], index=None,
                                        key=f"jq_{data['quiz_id']}_{i}") for i, q in enumerate(questions)]
                    submit = st.form_submit_button("Grade answers")
                if submit:
                    try:
                        result = grade(questions, answers)
                    except ValueError as exc:
                        st.warning(str(exc))
                    else:
                        store.record(student, "quiz_graded", data["name"],
                                     {**result, "attempt_id": data["quiz_id"]})
                        data["graded"] = result
                        st.rerun()
            if data.get("graded"):
                st.success(f"Score: {data['graded']['correct']}/{data['graded']['total']}")
                saved_answers = data["graded"].get("answers", [])
                for i, q in enumerate(questions):
                    with st.expander(q["question"]):
                        st.write("Your answer:", saved_answers[i] if i < len(saved_answers) else "Not recorded")
                        st.write("Correct answer:", q["options"][q["correct_index"]])
                        st.write(q["explanation"])
                plan = recommendation(data["graded"])
                st.info(plan["guidance"])
                if st.button("Generate recommended practice"):
                    try:
                        with st.spinner("Preparing targeted practice..."):
                            quiz = timed(student, "quiz_generated", data["name"], lambda: generate_quiz(
                                data["text"], 3, focus=plan["missed"], difficulty=plan["level"]))
                        data["quiz"] = quiz.model_dump()
                        data["quiz_id"] = uuid.uuid4().hex
                        data.pop("graded", None)
                        st.rerun()
                    except Exception as exc:
                        st.error(f"Could not generate targeted practice: {exc}")
                st.button("Next · Study room", on_click=go_to_stage, args=("4 · Study room",))
    else:
        if not data.get("text"):
            st.info("Choose a lecture section first.")
            return
        topic = data.get("focus", data["name"])
        st.write(f"Study topic · {topic}")
        if data.get("graded", {}).get("missed"):
            st.caption("Bring these questions to your group.")
            st.write(data["graded"]["missed"])
        if st.button("Create study room for this topic", type="primary"):
            profile = university_db.get_student(student)
            name = profile["first_name"] if profile else "Student"
            language = {"French": "Français", "Tunisian Arabic (Derja)": "تونسي"}.get(
                data.get("language"), "English")
            code = study_room_store.create_room(topic[:150], language)
            study_room_store.post_message(code, name, "student",
                "Study context: " + data["text"][:1000])
            if data.get("graded", {}).get("missed"):
                study_room_store.post_message(code, name, "student",
                    "Questions to revisit: " + "; ".join(data["graded"]["missed"])[:900])
            store.record(student, "room_created", topic)
            st.session_state.study_room_active = {"code": code, "name": name}
            st.session_state.portal_page = "study"
            st.rerun()
