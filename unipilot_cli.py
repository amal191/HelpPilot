from unipilot.graph import chat

STUDENT_ID = "STU001"
THREAD_ID = "test-session-001"

while True:
    message = input("\nStudent: ")

    if message.lower() in ["exit", "quit"]:
        break

    try:
        response = chat(
            student_id=STUDENT_ID,
            message=message,
            thread_id=THREAD_ID,
        )

        print("\nUniPilot:", response)

    except Exception as e:  # noqa: BLE001
        print("\nERROR:", e)
