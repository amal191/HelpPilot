"""Initialize UniPilot demo data and optionally index its documents."""

import argparse

from unipilot import learning_store, university_db
from unipilot.seed import seed_university_db


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--index", action="store_true", help="Index documents in unipilot/documents")
    args = parser.parse_args()
    university_db.init_university_db()
    if not learning_store.students():
        seed_university_db()
    if args.index:
        from unipilot.knowledge import ingest_documents
        print(f"Newly indexed chunks: {ingest_documents()}")
    status = learning_store.setup_status()
    print(f"Students: {status['students']}")
    print(f"Indexed chunks: {status['indexed_chunks']}")
    print("Groq configured:", status["groq"])


if __name__ == "__main__":
    main()
