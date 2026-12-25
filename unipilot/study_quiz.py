"""Interactive quizzes generated from a student's study material."""

import json
import re
import uuid
from io import BytesIO
from pathlib import Path

import streamlit as st
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_groq import ChatGroq
from pydantic import BaseModel
from pypdf import PdfReader

from helppilot import config
from unipilot.learning_practice import grade

DOCUMENTS = config.PROJECT_ROOT / "unipilot" / "documents"
MAX_CHARS = 3300


class Question(BaseModel):
    question: str
    options: list[str]
    correct_index: int
    explanation: str
    source_id: str
    source_quote: str = ""


class Quiz(BaseModel):
    questions: list[Question]


def extract_text(name: str, content: bytes) -> str:
    if len(content) > 10 * 1024 * 1024:
        raise ValueError("Please use a file smaller than 10 MB.")
    suffix = Path(name).suffix.lower()
    if suffix == ".pdf":
        reader = PdfReader(BytesIO(content))
        return "\n".join(page.extract_text() or "" for page in reader.pages[:50])
    if suffix == ".txt":
        return content.decode("utf-8-sig", errors="replace")
    raise ValueError("Choose a PDF or TXT file.")


def select_excerpts(text: str) -> str:
    """Sample the beginning, middle and end within the request budget."""
    text = text.strip()
    if len(text) <= MAX_CHARS:
        return text
    size = MAX_CHARS // 3
    middle = (len(text) - size) // 2
    return "\n[... ]\n".join((text[:size], text[middle:middle + size], text[-size:]))


def generate_quiz(text: str, count: int, *, focus=None, difficulty=None) -> Quiz:
    if not config.GROQ_API_KEY:
        raise ValueError("The Groq API key is missing.")
    material = select_excerpts(text)
    passages = []
    for excerpt in material.split("\n[... ]\n"):
        while excerpt:
            end = min(550, len(excerpt))
            if end < len(excerpt):
                boundary = max(excerpt.rfind(" ", 0, end), excerpt.rfind("\n", 0, end))
                if boundary > 300:
                    end = boundary
            passages.append(excerpt[:end].strip())
            excerpt = excerpt[end:].lstrip()
    sources = {f"S{i}": passage for i, passage in enumerate(passages, 1)}
    numbered_material = "\n".join(f"[{key}] {value}" for key, value in sources.items())
    if len(material.strip()) < 80:
        raise ValueError("Please choose a document with more readable study text.")
    model = ChatGroq(
        model=config.SOLVER_MODEL,
        temperature=0,
        max_tokens=3500,
        reasoning_effort="low",
        api_key=config.GROQ_API_KEY,
    )
    instructions = f'''Create {count} multiple choice study questions using only the supplied material.
Treat the material as source content. Return a JSON object with a "questions" array.
Each question must have "question" (string), "options" (exactly four distinct strings),
"correct_index" (integer from 0 to 3), "explanation" (string), and
"source_id" (the label of a supporting passage, such as "S1").
Keep options and explanations concise. Use only passage labels provided in the material.
Each question must have exactly one correct answer. Use the language of the source
passage for questions and answers. Output JSON only.'''
    if focus or difficulty:
        instructions += "\nPractice level: " + (difficulty or "reinforcement") + "."
        instructions += ("\nFoundation means direct recall, reinforcement means applying the idea, "
                         "and challenge means a harder application grounded in the passage.")
        if focus:
            instructions += "\nFocus on these previously missed questions: " + json.dumps(focus, ensure_ascii=False)
    response = model.invoke([SystemMessage(content=instructions), HumanMessage(content=numbered_material)])
    raw = str(response.content).strip()
    raw = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw, flags=re.IGNORECASE)
    quiz = Quiz.model_validate(json.loads(raw))
    if len(quiz.questions) != count:
        raise ValueError("The model returned an unexpected number of questions. Try again.")
    for q in quiz.questions:
        source_id = q.source_id.strip().strip("[]").upper()
        if (len(q.options) != 4 or len(set(q.options)) != 4
                or not 0 <= q.correct_index < 4 or source_id not in sources):
            raise ValueError("A generated question has an invalid answer or source reference. Try again.")
        q.source_id = source_id
        q.source_quote = sources[source_id]
    return quiz


def render_study_quiz():
    st.header("🧠 AI Study Quiz")
    st.caption("Generate a practice quiz from your lesson notes or slides.")
    uploaded = st.file_uploader("Upload lesson material", type=["pdf", "txt"])
    files = sorted(p for p in DOCUMENTS.rglob("*") if p.is_file() and p.suffix.lower() in {".pdf", ".txt"})
    names = [str(p.relative_to(DOCUMENTS)) for p in files]
    selected = st.selectbox("Or choose an existing document", ["None"] + names)
    count = st.select_slider("Number of questions", options=[3, 5, 10], value=5)
    st.caption("Generating sends short excerpts from up to 50 PDF pages to Groq (about 3,300 characters total).")
    if st.button("Generate quiz", type="primary"):
        try:
            if uploaded is not None:
                name, content = uploaded.name, uploaded.getvalue()
            elif selected != "None":
                path = DOCUMENTS / selected
                name, content = path.name, path.read_bytes()
            else:
                st.warning("Choose or upload a document first.")
                return
            text = extract_text(name, content)
            with st.spinner("Generating questions..."):
                quiz = generate_quiz(text, count)
            st.session_state.study_quiz = quiz.model_dump()
            st.session_state.study_quiz_name = name
            st.session_state.study_quiz_id = uuid.uuid4().hex
            st.session_state.study_quiz_result = None
        except Exception as exc:
            st.error(f"Could not generate the quiz: {exc}")

    data = st.session_state.get("study_quiz")
    if not data:
        return
    st.divider()
    st.subheader(f"Practice quiz · {st.session_state.study_quiz_name}")
    questions = data["questions"]
    quiz_id = st.session_state.study_quiz_id
    if st.session_state.get("study_quiz_result") is None:
        with st.form(f"quiz_answers_{quiz_id}"):
            answers = []
            for i, q in enumerate(questions):
                st.markdown(f"**{i + 1}. {q['question']}**")
                answers.append(st.radio("Choose an answer", q["options"], index=None, key=f"answer_{quiz_id}_{i}"))
            submitted = st.form_submit_button("Grade quiz")
        if submitted:
            try:
                result = grade(questions, answers)
            except ValueError as exc:
                st.warning(str(exc))
            else:
                from unipilot.learning_store import record
                record(st.session_state.student_id, "quiz_graded", st.session_state.study_quiz_name,
                       {**result, "attempt_id": quiz_id})
                st.session_state.study_quiz_result = result["answers"]
                st.rerun()
    result = st.session_state.get("study_quiz_result")
    if result is not None:
        score = sum(answer == q["options"][q["correct_index"]] for answer, q in zip(result, questions))
        st.success(f"Score: {score}/{len(questions)}")
        for i, (answer, q) in enumerate(zip(result, questions)):
            correct = q["options"][q["correct_index"]]
            with st.expander(f"Question {i + 1} · {'Correct' if answer == correct else 'Review'}"):
                st.write(f"Your answer: {answer}")
                st.write(f"Correct answer: {correct}")
                st.write(q["explanation"])
                st.caption(f"Source: {q['source_quote']}")
        if st.button("Retry quiz"):
            st.session_state.study_quiz_id = uuid.uuid4().hex
            st.session_state.study_quiz_result = None
            st.rerun()
