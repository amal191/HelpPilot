"""Offline checks for the evaluation harness, speech chunks and shared storage."""

import os
import subprocess
import sys
from collections import Counter

from unipilot import evaluate_learning, learning_store, neural_speech, study_room_store, university_db


def test_case_set_covers_three_languages():
    languages = Counter(case.get("language", "English") for case in evaluate_learning.CASES)
    assert languages == {"English": 3, "French": 3, "Tunisian Arabic (Derja)": 3}
    for case in evaluate_learning.CASES:
        assert case["text"].strip()
        assert case["question"].strip()
        assert case["expected"]


def test_daily_limit_detection():
    class RateLimitError(Exception):
        pass

    assert evaluate_learning.daily_limit(RateLimitError("429 requests per day reached"))
    assert evaluate_learning.daily_limit(RateLimitError("rate limit rpd exceeded"))
    assert not evaluate_learning.daily_limit(RateLimitError("token expired"))
    assert not evaluate_learning.daily_limit(ValueError("requests per day"))


def test_summarize_partial_report():
    rows = [
        {"topic": "Recursion", "language": "English", "answer": "x", "questions": [],
         "answer_keyword_match": True, "valid_questions": 3, "question_count": 3},
        {"topic": "Récursion", "language": "French", "quiz_error": "RateLimitError"},
    ]
    report = evaluate_learning.summarize(rows)
    assert report["cases"] == 2
    assert report["completed_cases"] == 1
    assert report["answer_matches"] == 1
    assert report["valid_questions"] == 3
    assert report["by_language"]["English"]["completed"] == 1
    assert report["by_language"]["French"]["completed"] == 0


def test_speech_chunks_respect_limit():
    text = ("Short sentence. " * 40).strip()
    chunks = neural_speech.speech_chunks(text, limit=100)
    assert len(chunks) > 1
    assert all(0 < len(chunk) <= 100 for chunk in chunks)


def test_unipilot_stores_share_one_database(tmp_path, monkeypatch):
    monkeypatch.setattr(university_db, "DATA_DIR", tmp_path)
    monkeypatch.setattr(university_db, "DB_PATH", tmp_path / "unipilot.db")
    university_db.init_university_db()

    learning_store.record("STU001", "quiz_graded", "Recursion", {"correct": 2, "total": 3})
    code = study_room_store.create_room("Recursion", "English")
    study_room_store.post_message(code, "STU001", "text", "Hello")

    assert learning_store.activity("STU001")[0]["details"]["correct"] == 2
    assert study_room_store.get_room(code)["topic"] == "Recursion"
    assert [m["body"] for m in study_room_store.get_messages(code)] == ["Hello"]
    assert list(tmp_path.iterdir()) == [tmp_path / "unipilot.db"]


def test_anonymous_hf_download_is_opt_outable():
    code = "import helppilot, os; print(os.environ.get('HF_TOKEN_PATH', ''))"
    project_root = str(university_db.DATA_DIR.parent)
    base_env = {**os.environ, "HF_TOKEN": "", "HUGGING_FACE_HUB_TOKEN": ""}
    base_env.pop("HF_TOKEN_PATH", None)
    base_env.pop("HF_HUB_DISABLE_IMPLICIT_TOKEN", None)

    default = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True,
        cwd=project_root, env={**base_env, "UNIPILOT_HF_ANONYMOUS": "1"}, check=True,
    )
    assert ".hf_no_token" in default.stdout.strip()

    opted_out = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True,
        cwd=project_root, env={**base_env, "UNIPILOT_HF_ANONYMOUS": "0"}, check=True,
    )
    assert ".hf_no_token" not in opted_out.stdout.strip()
