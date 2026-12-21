"""UniPilot knowledge-base ingestion command."""

from unipilot.knowledge import ingest_documents


def main():
    try:
        count = ingest_documents()

        print("\nUniPilot Knowledge Base")
        print("-----------------------")
        print(f"Successfully indexed {count} document chunks.")

    except FileNotFoundError as exc:
        print(f"\nINGESTION ERROR: {exc}")

    except Exception as exc:  # noqa: BLE001
        print(f"\nUNEXPECTED ERROR: {exc}")


if __name__ == "__main__":
    main()
