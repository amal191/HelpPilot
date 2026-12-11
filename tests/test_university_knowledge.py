
from pathlib import Path

import pytest

from langchain_core.documents import Document

from unipilot import knowledge


def test_document_hash_is_deterministic(tmp_path):
    document = tmp_path / "handbook.txt"
    document.write_text("University handbook", encoding="utf-8")

    first_hash = knowledge._document_hash(document)
    second_hash = knowledge._document_hash(document)

    assert first_hash == second_hash


def test_document_hash_changes_when_content_changes(tmp_path):
    document = tmp_path / "handbook.txt"

    document.write_text("Original content", encoding="utf-8")
    original_hash = knowledge._document_hash(document)

    document.write_text("Updated content", encoding="utf-8")
    updated_hash = knowledge._document_hash(document)

    assert original_hash != updated_hash


def test_load_documents_reads_txt(tmp_path, monkeypatch):
    document = tmp_path / "handbook.txt"
    document.write_text(
        "Course registration information.",
        encoding="utf-8",
    )

    monkeypatch.setattr(
        knowledge,
        "DOCUMENTS_DIR",
        tmp_path,
    )

    documents = knowledge._load_documents()

    assert len(documents) == 1
    assert "Course registration" in documents[0].page_content


def test_load_documents_returns_empty_for_empty_folder(
    tmp_path,
    monkeypatch,
):
    monkeypatch.setattr(
        knowledge,
        "DOCUMENTS_DIR",
        tmp_path,
    )

    assert knowledge._load_documents() == []


def test_ingestion_rejects_empty_folder(
    tmp_path,
    monkeypatch,
):
    monkeypatch.setattr(
        knowledge,
        "DOCUMENTS_DIR",
        tmp_path,
    )

    with pytest.raises(FileNotFoundError):
        knowledge.ingest_documents()
