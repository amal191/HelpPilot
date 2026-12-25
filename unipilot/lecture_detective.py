"""Summarize lecture material in manageable, source-linked sections."""

import hashlib
import json
import re
from io import BytesIO
from pathlib import Path

import streamlit as st
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_groq import ChatGroq
from pydantic import BaseModel
from pypdf import PdfReader

from helppilot import config
from unipilot.study_quiz import generate_quiz

SECTION_CHARS = 3200
MAX_PAGES = 100


class Concept(BaseModel):
    term: str
    explanation: str
    example: str


class ReviewQuestion(BaseModel):
    question: str
    answer: str


class LectureReport(BaseModel):
    summary: str
    concepts: list[Concept]
    revision_notes: list[str]
    review_questions: list[ReviewQuestion]


def split_page(text: str) -> list[str]:
    pieces = []
    text = text.strip()
    while len(text) > SECTION_CHARS:
        end = max(text.rfind("\n", 0, SECTION_CHARS), text.rfind(" ", 0, SECTION_CHARS))
        if end < SECTION_CHARS // 2:
            end = SECTION_CHARS
        pieces.append(text[:end].strip())
        text = text[end:].strip()
    if text:
        pieces.append(text)
    return pieces


def read_sections(name: str, content: bytes) -> list[dict]:
    if len(content) > 10 * 1024 * 1024:
        raise ValueError("Please choose a file smaller than 10 MB.")
    suffix = Path(name).suffix.lower()
    if suffix == ".pdf":
        reader = PdfReader(BytesIO(content))
        pages = [(i + 1, reader.pages[i].extract_text() or "")
                 for i in range(min(len(reader.pages), MAX_PAGES))]
    elif suffix == ".txt":
        pages = [(None, content.decode("utf-8-sig", errors="replace"))]
    else:
        raise ValueError("Choose a PDF or TXT file.")
    sections = []
    current = {"text": "", "first_page": None, "last_page": None}
    for page, text in pages:
        for piece in split_page(text):
            if current["text"] and len(current["text"]) + len(piece) + 2 > SECTION_CHARS:
                sections.append(current)
                current = {"text": "", "first_page": None, "last_page": None}
            current["text"] = (current["text"] + "\n\n" + piece).strip()
            if page is not None:
                if current["first_page"] is None:
                    current["first_page"] = page
                current["last_page"] = page
    if current["text"]:
        sections.append(current)
    if not sections or not any(len(s["text"].strip()) >= 80 for s in sections):
        raise ValueError("No readable lecture text found. Scanned PDFs may need OCR first.")
    return sections


def section_label(section: dict, index: int) -> str:
    first, last = section["first_page"], section["last_page"]
    if first is None:
        return f"Section {index + 1}"
    pages = f"page {first}" if first == last else f"pages {first}–{last}"
    return f"Section {index + 1} · {pages}"


def analyze_section(text: str, language: str) -> LectureReport:
    if not config.GROQ_API_KEY:
        raise ValueError("The Groq API key is missing.")
    if len(text.strip()) < 80:
        raise ValueError("This section has too little text to summarize.")
    language_instruction = ("Use the language of the lecture." if language == "Same as lecture"
                            else f"Write the report in {language}.")
    instructions = f'''Analyze the supplied lecture section for a student. {language_instruction}
Return only a JSON object with these fields:
"summary": a concise paragraph,
"concepts": an array of up to 5 objects with "term", "explanation", "example",
"revision_notes": an array of up to 5 short study points,
"review_questions": an array of up to 3 objects with "question" and "answer".
Base the summary and concepts on the supplied section. Give a simple illustrative
example for each concept and label examples you create as illustrative. Avoid
claims unsupported by the section. Keep the output concise.'''
    model = ChatGroq(model=config.SOLVER_MODEL, temperature=0, max_tokens=2800,
                     reasoning_effort="low", api_key=config.GROQ_API_KEY)
    response = model.invoke([SystemMessage(content=instructions), HumanMessage(content=text[:SECTION_CHARS])])
    raw = re.sub(r"^```(?:json)?\s*|\s*```$", "", str(response.content).strip(), flags=re.IGNORECASE)
    return LectureReport.model_validate(json.loads(raw))


def report_markdown(report: dict, label: str) -> str:
    lines = [f"## {label}", "", "### Summary", report["summary"], "", "### Key concepts"]
    for concept in report["concepts"]:
        lines.extend([f"**{concept['term']}**", concept["explanation"],
                      f"Example: {concept['example']}", ""])
    lines.extend(["### Revision notes", *[f"- {note}" for note in report["revision_notes"]],
                  "", "### Review questions"])
    for item in report["review_questions"]:
        lines.extend([f"- {item['question']}", f"  Answer: {item['answer']}"])
    return "\n".join(lines)


def render_lecture_detective():
    st.header("📄 Lecture Detective")
    st.caption("Turn lecture notes into summaries, concepts and revision questions.")
    upload = st.file_uploader("Upload a lecture PDF or TXT", type=["pdf", "txt"], key="lecture_upload")
    if upload is None:
        st.info("Upload a lecture to get started. Files up to 10 MB and the first 100 PDF pages are supported.")
        return
    content = upload.getvalue()
    digest = hashlib.sha256(content).hexdigest()
    cached = st.session_state.get("lecture_sections")
    if not cached or cached[0] != digest:
        try:
            with st.spinner("Reading lecture..."):
                sections = read_sections(upload.name, content)
            st.session_state.lecture_sections = (digest, sections)
        except Exception as exc:
            st.error(f"Could not read the lecture: {exc}")
            return
    else:
        sections = cached[1]
    labels = [section_label(section, i) for i, section in enumerate(sections)]
    index = st.selectbox("Lecture section", range(len(sections)), format_func=lambda i: labels[i],
                         key=f"lecture_section_{digest}")
    language = st.selectbox("Report language", ["Same as lecture", "English", "French", "Arabic"])
    st.caption("Each section is analyzed separately. Generating sends its text to Groq.")
    with st.expander("Preview source text"):
        st.text(sections[index]["text"])
    reports = st.session_state.setdefault("lecture_reports", {})
    key = (digest, index, language)
    if st.button("Analyze section", type="primary"):
        try:
            with st.spinner("Analyzing lecture section..."):
                report = analyze_section(sections[index]["text"], language)
            reports[key] = report.model_dump()
        except Exception as exc:
            st.error(f"Could not analyze this section: {exc}")
    if key not in reports:
        return
    report = reports[key]
    if st.button("Continue this section in Learning Journey"):
        from unipilot.learning_journey import use_section
        use_section(f"{upload.name} · {labels[index]}", sections[index], report)
        st.session_state.portal_page = "journey"
        st.session_state.journey_stage = "2 · Tutor"
        st.rerun()
    st.subheader("Summary")
    st.write(report["summary"])
    st.subheader("Key concepts")
    for concept in report["concepts"]:
        with st.expander(concept["term"]):
            st.write(concept["explanation"])
            st.markdown("**Example**")
            st.write(concept["example"])
    st.subheader("Revision notes")
    for note in report["revision_notes"]:
        st.write(f"• {note}")
    st.subheader("Review questions")
    for item in report["review_questions"]:
        with st.expander(item["question"]):
            st.write(item["answer"])
    markdown = f"# {upload.name}\n\n" + report_markdown(report, labels[index])
    st.download_button("Download section notes", markdown, file_name="lecture-notes.md", mime="text/markdown")
    if st.button("Practice this section · 3 questions"):
        try:
            import uuid

            with st.spinner("Creating practice quiz..."):
                quiz = generate_quiz(sections[index]["text"], 3)
            st.session_state.study_quiz = quiz.model_dump()
            st.session_state.study_quiz_name = f"{upload.name} · {labels[index]}"
            st.session_state.study_quiz_id = uuid.uuid4().hex
            st.session_state.study_quiz_result = None
            st.session_state.portal_page = "quiz"
            st.rerun()
        except Exception as exc:
            st.error(f"Could not create the practice quiz: {exc}")
    st.caption(f"Analyzed {sum((digest, i, language) in reports for i in range(len(sections)))}/{len(sections)} sections in this language.")
