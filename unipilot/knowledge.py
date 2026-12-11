
"""UniPilot university knowledge base.

Features:
- PDF/TXT document ingestion
- Deterministic chunk IDs
- Duplicate-safe document synchronization
- Semantic retrieval
- CrossEncoder reranking
- Relevance filtering
- Source citations
"""

import hashlib
from functools import lru_cache
from pathlib import Path

from langchain_core.tools import tool
from langchain_community.vectorstores import Chroma
from langchain_community.embeddings import HuggingFaceEmbeddings
from langchain_community.document_loaders import PyPDFLoader, TextLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter
from sentence_transformers import CrossEncoder

from helppilot import config


DOCUMENTS_DIR = config.PROJECT_ROOT / "unipilot" / "documents"
VECTOR_DIR = config.CHROMA_DIR / "unipilot"

COLLECTION_NAME = "unipilot_kb"

# Experimental threshold: validate with a larger test dataset.
RERANKER_THRESHOLD = 0.0

DOCUMENTS_DIR.mkdir(parents=True, exist_ok=True)
VECTOR_DIR.mkdir(parents=True, exist_ok=True)


@lru_cache(maxsize=1)
def get_embeddings():
    return HuggingFaceEmbeddings(
        model_name=config.EMBEDDING_MODEL
    )


@lru_cache(maxsize=1)
def get_vector_store():
    return Chroma(
        collection_name=COLLECTION_NAME,
        embedding_function=get_embeddings(),
        persist_directory=str(VECTOR_DIR),
    )


@lru_cache(maxsize=1)
def get_reranker():
    return CrossEncoder(config.RERANK_MODEL)


def _load_documents():
    """Load supported university documents."""

    documents = []

    for path in sorted(DOCUMENTS_DIR.rglob("*")):
        if not path.is_file():
            continue

        if path.suffix.lower() == ".pdf":
            documents.extend(
                PyPDFLoader(str(path)).load()
            )

        elif path.suffix.lower() == ".txt":
            documents.extend(
                TextLoader(
                    str(path),
                    autodetect_encoding=True,
                ).load()
            )

    return documents


def _document_hash(path: Path) -> str:
    """Calculate document content hash."""

    return hashlib.sha256(
        path.read_bytes()
    ).hexdigest()


def ingest_documents():
    """Synchronize source documents with ChromaDB."""

    documents = _load_documents()

    if not documents:
        raise FileNotFoundError(
            f"No PDF or TXT documents found in {DOCUMENTS_DIR}"
        )

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=900,
        chunk_overlap=150,
    )

    chunks = splitter.split_documents(documents)

    vector_store = get_vector_store()

    grouped_chunks = {}

    for chunk in chunks:
        source = Path(
            chunk.metadata["source"]
        ).resolve()

        content_hash = _document_hash(source)
        source_key = str(source)

        grouped_chunks.setdefault(
            source_key, []
        ).append((chunk, content_hash))

    collection = vector_store._collection

    existing = collection.get(
        include=["metadatas"]
    )

    existing_ids = existing["ids"]
    existing_metadata = existing["metadatas"]

    existing_hashes = {}

    for chunk_id, metadata in zip(
        existing_ids,
        existing_metadata,
    ):
        if metadata:
            source = metadata.get("source")

            if source:
                existing_hashes.setdefault(
                    source, set()
                ).add(
                    metadata.get("content_hash")
                )

    current_sources = set(grouped_chunks.keys())

    indexed_count = 0

    # Remove documents that no longer exist.
    for source in existing_hashes:
        if source not in current_sources:
            collection.delete(
                where={"source": source}
            )

    for source, source_chunks in grouped_chunks.items():

        content_hash = source_chunks[0][1]

        # Skip unchanged documents.
        if content_hash in existing_hashes.get(source, set()):
            continue

        # Remove previous version.
        collection.delete(
            where={"source": source}
        )

        ids = []
        prepared_chunks = []

        for index, (chunk, _) in enumerate(source_chunks):

            chunk.metadata["content_hash"] = content_hash

            chunk_id = hashlib.sha256(
                f"{source}:{content_hash}:{index}".encode()
            ).hexdigest()

            ids.append(chunk_id)
            prepared_chunks.append(chunk)

        vector_store.add_documents(
            documents=prepared_chunks,
            ids=ids,
        )

        indexed_count += len(prepared_chunks)

    return indexed_count


@tool
def search_university_knowledge(question: str) -> str:
    """Search university documents for official information."""

    if not question or not question.strip():
        return "Please provide a university-related question."

    try:
        results = get_vector_store().similarity_search_with_score(
            question,
            k=8,
        )

        if not results:
            return "No relevant university documents were found."

        documents = [
            doc for doc, distance in results
        ]

        pairs = [
            (question, doc.page_content)
            for doc in documents
        ]

        scores = get_reranker().predict(pairs)

        ranked = sorted(
            zip(documents, scores),
            key=lambda item: float(item[1]),
            reverse=True,
        )

        # Reject irrelevant results.
        relevant = [
            (doc, float(score))
            for doc, score in ranked
            if float(score) > RERANKER_THRESHOLD
        ]

        if not relevant:
            return (
                "I couldn't find relevant information "
                "in the university documents to answer this question."
            )

        output = []

        for doc, score in relevant[:4]:

            source = doc.metadata.get(
                "source",
                "University document",
            )

            page = doc.metadata.get("page")

            citation = Path(source).name

            if page is not None:
                citation += f", page {int(page) + 1}"

            output.append(
                f"[Source: {citation}]\n"
                f"{doc.page_content}"
            )

        return "\n\n---\n\n".join(output)

    except Exception as exc:
        return f"Knowledge retrieval is unavailable: {exc}"
