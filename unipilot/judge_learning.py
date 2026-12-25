"""Assess a synthetic learning evaluation report with a separate model call."""

import argparse
import json
from pathlib import Path
import time

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_groq import ChatGroq
from pydantic import BaseModel

from helppilot import config
from unipilot.evaluate_learning import CASES


class QuestionReview(BaseModel):
    correct: bool
    unambiguous: bool
    grounded: bool
    useful: bool
    note: str


class Review(BaseModel):
    answer_correct: bool
    answer_note: str
    questions: list[QuestionReview]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    parser.add_argument("--output", type=Path, default=Path("learning_judgment.json"))
    args = parser.parse_args()
    if not config.GROQ_API_KEY:
        raise SystemExit("GROQ_API_KEY is missing.")
    report = json.loads(args.report.read_text())
    cases = {case["topic"]: case for case in CASES}
    model = ChatGroq(model=config.SOLVER_MODEL, temperature=0, max_tokens=1800,
                     reasoning_effort="low", api_key=config.GROQ_API_KEY)
    reviews = []
    for row in report["results"]:
        case = cases[row["topic"]]
        if "answer" not in row or "questions" not in row:
            reviews.append({"topic": row["topic"], "language": case.get("language", "English"),
                            "error": "Generation was incomplete."})
            continue
        instructions = """Evaluate the supplied tutor answer and quiz against the source passage.
Return JSON with answer_correct (boolean), answer_note (string), and questions (array).
For each quiz question in order, return correct (the selected answer is correct),
unambiguous (exactly one option is correct), grounded (supported by the passage),
useful (a meaningful learning question), and note (short string). Judge each
independently. Flag unsupported or misleading content. Output JSON only."""
        start = time.perf_counter()
        try:
            response = model.invoke([SystemMessage(content=instructions), HumanMessage(content=json.dumps({
                "source": case["text"], "question": case["question"], "answer": row["answer"],
                "quiz": row["questions"],
            }, ensure_ascii=False))])
            raw = str(response.content).strip()
            if raw.startswith(chr(96) * 3):
                raw = raw.split("\n", 1)[-1].removesuffix(chr(96) * 3).strip()
            review = Review.model_validate(json.loads(raw))
            if len(review.questions) != len(row["questions"]):
                raise ValueError("Judge returned an unexpected number of questions.")
            reviews.append({"topic": row["topic"], "language": case.get("language", "English"), **review.model_dump(),
                            "seconds": round(time.perf_counter() - start, 2)})
        except Exception as exc:
            reviews.append({"topic": row["topic"], "error": str(exc)})
    valid = [r for r in reviews if "answer_correct" in r]
    questions = [q for r in valid for q in r["questions"]]
    summary = {
        "reviewed_cases": len(valid), "requested_cases": len(reviews),
        "correct_answers": sum(r["answer_correct"] for r in valid),
        "reviewed_questions": len(questions),
        "quiz_criteria_passes": {key: sum(q[key] for q in questions)
                                  for key in ("correct", "unambiguous", "grounded", "useful")},
        "by_language": {
            language: {
                "reviewed_cases": sum(r["language"] == language for r in valid),
                "correct_answers": sum(r["language"] == language and r["answer_correct"] for r in valid),
                "reviewed_questions": sum(len(r["questions"]) for r in valid if r["language"] == language),
                "correct_questions": sum(q["correct"] for r in valid if r["language"] == language
                                         for q in r["questions"]),
            }
            for language in sorted({r["language"] for r in valid})
        },
        "note": "Small synthetic sample. The same model family generates and judges outputs; "
                "human review is needed for independent validation.",
        "reviews": reviews,
    }
    args.output.write_text(json.dumps(summary, ensure_ascii=False, indent=2))
    print(json.dumps({k: v for k, v in summary.items() if k != "reviews"}, indent=2))


if __name__ == "__main__":
    main()
