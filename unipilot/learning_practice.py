"""Shared grading and targeted practice recommendations."""


def grade(questions, answers):
    if len(questions) != len(answers) or any(a is None for a in answers):
        raise ValueError("Answer every question first.")
    missed = [q["question"] for a, q in zip(answers, questions)
              if a != q["options"][q["correct_index"]]]
    return {"correct": len(questions) - len(missed), "total": len(questions),
            "missed": missed, "answers": list(answers)}


def recommendation(result):
    """Choose a practice level from the latest attempt's observed score."""
    if not result or not result["total"]:
        return None
    ratio = result["correct"] / result["total"]
    if ratio < 0.5:
        level, guidance = "foundation", "Review the basics with simpler questions."
    elif ratio < 1:
        level, guidance = "reinforcement", "Practice the concepts you missed."
    else:
        level, guidance = "challenge", "Try a more challenging application."
    return {"level": level, "guidance": guidance, "missed": result.get("missed", [])}
