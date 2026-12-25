"""Optional Groq neural speech playback for the Voice Tutor."""

import hashlib
import re
import wave
from io import BytesIO
from urllib.parse import quote

import streamlit as st
from groq import Groq

from helppilot import config

ENGLISH_MODEL = "canopylabs/orpheus-v1-english"
ARABIC_MODEL = "canopylabs/orpheus-arabic-saudi"
ENGLISH_VOICE = "hannah"
ARABIC_VOICE = "noura"


def speech_chunks(text: str, limit: int = 190) -> list[str]:
    """Split at sentence or word boundaries for the speech endpoint's 200-character limit."""
    text = " ".join(text.split())
    chunks = []
    while len(text) > limit:
        window = text[:limit + 1]
        endings = list(re.finditer(r"[.!?؟؛]\s+", window))
        end = endings[-1].end() if endings and endings[-1].end() >= limit // 2 else window.rfind(" ")
        if end < limit // 2:
            end = limit
        chunks.append(text[:end].strip())
        text = text[end:].strip()
    if text:
        chunks.append(text)
    return chunks


def join_wavs(parts: list[bytes]) -> bytes:
    frames = []
    params = None
    for part in parts:
        with wave.open(BytesIO(part), "rb") as wav:
            current = (wav.getnchannels(), wav.getsampwidth(), wav.getframerate(), wav.getcomptype())
            if params is not None and current != params:
                raise ValueError("The speech segments have incompatible audio formats.")
            params = current
            frames.append(wav.readframes(wav.getnframes()))
    if params is None:
        raise ValueError("No audio was generated.")
    channels, width, rate, compression = params
    if compression != "NONE":
        raise ValueError("Unsupported speech audio format.")
    silence = (b"\x80" if width == 1 else b"\x00" * width) * channels * int(rate * 0.14)
    buffer = BytesIO()
    with wave.open(buffer, "wb") as wav:
        wav.setnchannels(channels)
        wav.setsampwidth(width)
        wav.setframerate(rate)
        wav.writeframes(silence.join(frames))
    return buffer.getvalue()


def generate_speech(text: str, model: str, voice: str, parts: list[bytes], progress) -> bytes:
    if not config.GROQ_API_KEY:
        raise ValueError("The Groq API key is missing.")
    chunks = speech_chunks(text)
    if not chunks:
        raise ValueError("There is no answer to read.")
    client = Groq(api_key=config.GROQ_API_KEY)
    for index in range(len(parts), len(chunks)):
        response = client.audio.speech.create(
            model=model, voice=voice, input=chunks[index], response_format="wav"
        )
        parts.append(response.read())
        progress((index + 1) / len(chunks))
    return join_wavs(parts)


def show_speech_error(message: str, model: str):
    if "model_terms_required" in message:
        url = "https://console.groq.com/playground?model=" + quote(model, safe="")
        st.warning("Groq requires your organization admin to accept this voice model's terms.")
        st.markdown(f"[Open the model in Groq Console]({url})")
        st.caption("After an authorized admin accepts the terms, select Retry natural voice.")
    else:
        st.error(f"Could not generate speech: {message}")


def render_speech(answer: str, language: str, enabled: bool = False):
    if not enabled:
        st.caption("Natural AI voice is off. Enable the toggle above to generate audio "
                   "(long answers use multiple Groq requests and may incur charges).")
        return
    primary = language.lower().split("-")[0]
    if primary not in {"en", "ar"}:
        st.info("Natural AI speech is currently available for English and Arabic. "
                "Your tutor's text answer is still available.")
        return

    model = ENGLISH_MODEL if primary == "en" else ARABIC_MODEL
    voice = ENGLISH_VOICE if primary == "en" else ARABIC_VOICE
    if primary == "ar":
        st.caption("Natural Arabic voices use a Saudi accent. Tunisian pronunciation and French words may vary.")
    st.caption("Natural AI voice is enabled on your request. Long answers use multiple Groq "
               "requests and may incur charges.")
    fingerprint = hashlib.sha256(f"{model}\0{voice}\0{answer}".encode()).hexdigest()
    saved = st.session_state.get("tutor_neural_audio")
    failure = st.session_state.get("tutor_neural_failure")
    retry = False
    if failure and failure[0] == fingerprint:
        show_speech_error(failure[1], model)
        retry = st.button("Retry natural voice", key="retry_tutor_audio")
    generated = False
    if (not saved or saved[0] != fingerprint) and (not failure or failure[0] != fingerprint or retry):
        cached_parts = st.session_state.get("tutor_neural_parts")
        if not cached_parts or cached_parts[0] != fingerprint:
            st.session_state.tutor_neural_parts = (fingerprint, [])
        parts = st.session_state.tutor_neural_parts[1]
        progress = st.progress(0.0, text="Preparing your tutor's voice...")
        try:
            audio = generate_speech(answer, model, voice, parts, progress.progress)
            st.session_state.tutor_neural_audio = (fingerprint, audio)
            st.session_state.tutor_neural_failure = None
            st.session_state.tutor_neural_parts = None
            generated = True
        except Exception as exc:
            st.session_state.tutor_neural_failure = (fingerprint, str(exc))
            show_speech_error(str(exc), model)
        finally:
            progress.empty()
    saved = st.session_state.get("tutor_neural_audio")
    if saved and saved[0] == fingerprint:
        st.audio(saved[1], format="audio/wav", autoplay=generated)
