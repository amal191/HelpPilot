"""Multilingual voice tutoring using Groq transcription and browser speech playback."""

import json
import re

import streamlit as st
from groq import Groq
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langchain_groq import ChatGroq
from pydantic import BaseModel

from helppilot import config
from unipilot.neural_speech import render_speech

LANGUAGES = ["Auto detect", "Tunisian Arabic (Derja)", "Arabic", "French", "English",
             "Spanish", "Italian", "German", "Turkish", "Hindi", "Chinese"]
SPEECH_CODES = {"Tunisian Arabic (Derja)": "ar-TN", "Arabic": "ar-SA", "French": "fr-FR",
                "English": "en-US", "Spanish": "es-ES", "Italian": "it-IT",
                "German": "de-DE", "Turkish": "tr-TR", "Hindi": "hi-IN", "Chinese": "zh-CN"}


class TutorReply(BaseModel):
    answer: str
    speech_language: str


def transcribe_audio(audio: bytes, language: str) -> str:
    if not config.GROQ_API_KEY:
        raise ValueError("The Groq API key is missing.")
    if len(audio) > 20 * 1024 * 1024:
        raise ValueError("Please record a shorter clip (under 20 MB).")
    options = {}
    if language == "Tunisian Arabic (Derja)":
        options["prompt"] = "حديث بالدارجة التونسية، ينجم يخلط العربي والفرنسي والإنجليزي. Preserve code switching."
    elif language != "Auto detect" and language in SPEECH_CODES:
        options["language"] = SPEECH_CODES[language].split("-")[0]
    client = Groq(api_key=config.GROQ_API_KEY)
    result = client.audio.transcriptions.create(
        file=("recording.wav", audio), model="whisper-large-v3", temperature=0,
        response_format="json", **options,
    )
    return result.text.strip()


def tutor_answer(question: str, language: str, history: list[dict]) -> TutorReply:
    if not config.GROQ_API_KEY:
        raise ValueError("The Groq API key is missing.")
    if language == "Tunisian Arabic (Derja)":
        language_rule = ("Reply in natural Tunisian Arabic (Derja), using Arabic script. "
                         "Keep familiar French and English technical terms when useful. "
                         "Set speech_language to ar-TN.")
    elif language == "Auto detect":
        language_rule = ("Reply in the language or dialect used by the student. If Tunisian Derja "
                         "is used, reply in Tunisian Arabic and set speech_language to ar-TN. "
                         "Otherwise set speech_language to a BCP 47 language tag.")
    else:
        language_rule = f"Reply in {language}. Set speech_language to {SPEECH_CODES[language]}."
    instructions = f'''You are UniPilot's warm, encouraging university study tutor. {language_rule}
Speak like a patient tutor sitting beside the student. Use natural spoken sentences,
contractions where appropriate, and a relaxed, respectful tone. Be curious about what
the student is learning. Never sound like a scripted customer service agent.
Start by connecting to the student's actual question. Explain one idea at a time,
with a concrete everyday example when useful. If the student is struggling, reassure
them briefly and break the task into a manageable first step. Celebrate specific
progress when it is evident. Avoid automatic praise, pet names, and excessive emojis.
When helpful, finish with one inviting question or a tiny practice challenge tied to
the topic. Vary your phrasing. Keep answers short enough to listen to comfortably.
Use plain text with natural punctuation, without markdown lists or code fences.
Ask for clarification when needed. Do not invent university rules.
Return only JSON with "answer" (plain text) and "speech_language" (a BCP 47 tag).'''
    messages = [SystemMessage(content=instructions)]
    for item in history[-6:]:
        cls = HumanMessage if item["role"] == "user" else AIMessage
        messages.append(cls(content=item["content"][:900]))
    messages.append(HumanMessage(content=question[:2000]))
    model = ChatGroq(model=config.SOLVER_MODEL, temperature=0, max_tokens=900,
                     reasoning_effort="low", api_key=config.GROQ_API_KEY)
    response = model.invoke(messages)
    raw = re.sub(r"^```(?:json)?\s*|\s*```$", "", str(response.content).strip(), flags=re.IGNORECASE)
    reply = TutorReply.model_validate(json.loads(raw))
    if language in SPEECH_CODES:
        reply.speech_language = SPEECH_CODES[language]
    elif not re.fullmatch(r"[a-zA-Z]{2,3}(?:-[a-zA-Z0-9]{2,8})*", reply.speech_language):
        reply.speech_language = "en-US"
    return reply


def render_voice_tutor():
    st.header("🎙️ Voice Tutor")
    st.caption("Speak or type in your preferred language. Tunisian Derja and mixed French/English are supported on a best-effort basis.")
    language = st.selectbox("Tutor language", LANGUAGES, key="voice_tutor_language")
    st.caption("Recording is sent to Groq only when you choose Transcribe. Review the transcript before sending it.")
    if "voice_tutor_history" not in st.session_state:
        st.session_state.voice_tutor_history = []
    if "voice_tutor_draft" not in st.session_state:
        st.session_state.voice_tutor_draft = ""
    if "voice_tutor_version" not in st.session_state:
        st.session_state.voice_tutor_version = 0
    if st.button("Clear tutor conversation"):
        st.session_state.voice_tutor_history = []
        st.session_state.voice_tutor_draft = ""
        st.session_state.voice_tutor_version += 1
        st.rerun()
    version = st.session_state.voice_tutor_version
    recording = st.audio_input("Record your question", key=f"tutor_audio_{version}")
    if st.button("Transcribe recording", disabled=recording is None):
        try:
            with st.spinner("Transcribing..."):
                transcript = transcribe_audio(recording.getvalue(), language)
            if not transcript:
                st.warning("No speech was detected. Please record again.")
            else:
                st.session_state.voice_tutor_draft = transcript
                st.session_state.voice_tutor_version += 1
                st.rerun()
        except Exception as exc:
            st.error(f"Could not transcribe: {exc}")
    version = st.session_state.voice_tutor_version
    for item in st.session_state.voice_tutor_history:
        with st.chat_message(item["role"]):
            st.write(item["content"])
    draft = st.text_area("Review or type your question", value=st.session_state.voice_tutor_draft,
                         max_chars=2000, key=f"tutor_draft_{version}")
    if st.button("Ask tutor", type="primary"):
        if not draft.strip():
            st.warning("Enter a question first.")
        else:
            try:
                with st.spinner("Tutor is thinking..."):
                    reply = tutor_answer(draft.strip(), language, st.session_state.voice_tutor_history)
                st.session_state.voice_tutor_history.extend([
                    {"role": "user", "content": draft.strip()},
                    {"role": "assistant", "content": reply.answer, "language": reply.speech_language},
                ])
                st.session_state.voice_tutor_draft = ""
                st.session_state.voice_tutor_version += 1
                st.rerun()
            except Exception as exc:
                st.error(f"Could not answer: {exc}")
    answers = [item for item in st.session_state.voice_tutor_history if item["role"] == "assistant"]
    if answers:
        voice_enabled = st.toggle(
            "Generate natural AI voice (uses extra Groq requests)",
            key="voice_tutor_speech_opt_in",
            value=False,
        )
        render_speech(answers[-1]["content"], answers[-1].get("language", "en-US"),
                      enabled=voice_enabled)
