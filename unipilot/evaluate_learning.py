"""Evaluate UniPilot learning flows with small synthetic study passages."""

import argparse
import json
from pathlib import Path
import time

CASES = [
    {"topic": "Recursion", "text": "A recursive function calls itself on a smaller input. "
     "A base case stops the recursion. For factorial, factorial(0) returns 1. "
     "For positive n, factorial(n) equals n multiplied by factorial(n-1).",
     "question": "What stops recursion?", "expected": ["base case", "base condition"]},
    {"topic": "Fractions", "text": "A fraction has a numerator and denominator. "
     "The denominator tells how many equal parts make a whole. The numerator tells "
     "how many parts are counted. To add fractions with equal denominators, add the numerators.",
     "question": "What does the denominator tell us?", "expected": ["equal parts", "equal part"]},
    {"topic": "Electric circuits", "text": "In a series circuit, components share one path "
     "for current. In a parallel circuit, current has multiple paths. Voltage across "
     "each branch of an ideal parallel circuit is the same.",
     "question": "How many paths does current have in a series circuit?",
     "expected": ["one path", "single path", "one route"]},
]

CASES += [
    {"topic": "Récursion", "language": "French", "text":
     "Une fonction récursive s’appelle elle-même sur une entrée plus petite. "
     "Le cas de base arrête les appels. Par exemple, factorielle(0) vaut 1.",
     "question": "Qu’est-ce qui arrête la récursion ?", "expected": ["cas de base"]},
    {"topic": "Fractions françaises", "language": "French", "text":
     "Une fraction contient un numérateur et un dénominateur. Le dénominateur indique "
     "le nombre de parts égales dans un tout. Le numérateur indique les parts comptées.",
     "question": "Que représente le dénominateur ?", "expected": ["parts égales", "parties égales"]},
    {"topic": "Circuit en série", "language": "French", "text":
     "Dans un circuit en série, le courant suit un seul chemin. Dans un circuit en parallèle, "
     "il peut suivre plusieurs branches. La tension est identique sur chaque branche idéale.",
     "question": "Combien de chemins le courant a-t-il en série ?", "expected": ["un seul", "un chemin"]},
    {"topic": "Recursion Derja", "language": "Tunisian Arabic (Derja)", "text":
     "في الـ recursion، الفنكسيون تنادي روحها بمدخل أصغر. الـ base case هي الحالة "
     "اللي توقف النداءات. في مثال factorial، factorial(0) ترجع 1.",
     "question": "شنوّة اللي يوقّف الـ recursion؟", "expected": ["base case", "الحالة الأساسية"]},
    {"topic": "Fractions Derja", "language": "Tunisian Arabic (Derja)", "text":
     "في الكسر عنا البسط والمقام. المقام يبيّن في قداش من جزء متساوي تقسّم الكل. "
     "البسط يبيّن قداش من جزء ناخذو.",
     "question": "شنوّة يبيّن المقام؟", "expected": ["أجزاء متساوية", "جزء متساوي", "أجزاء متساوي", "parts"]},
    {"topic": "Series circuit Derja", "language": "Tunisian Arabic (Derja)", "text":
     "في circuit en série، التيار عندو طريق واحد يعدّي منو. في parallèle، "
     "ينجم يعدّي من برشا فروع. التوتر هو نفسو على كل فرع مثالي في parallèle.",
     "question": "قداش من طريق عند التيار في série؟", "expected": ["طريق واحد", "مسار واحد", "one path"]},
]


def daily_limit(exc):
    return type(exc).__name__ == "RateLimitError" and (
        "requests per day" in str(exc).lower() or "rpd" in str(exc).lower())


def evaluate(previous=None):
    from unipilot.voice_tutor import tutor_answer
    from unipilot.study_quiz import generate_quiz

    prior = {r["topic"]: r for r in (previous or [])}
    results = []
    paused = False
    for case in CASES:
        language = case.get("language", "English")
        row = dict(prior.get(case["topic"], {}), topic=case["topic"], language=language)
        if paused:
            results.append(row)
            continue
        if "answer" not in row:
            row.pop("answer_error", None)
            start = time.perf_counter()
            try:
                reply = tutor_answer(case["question"] + "\nUse this passage: " + case["text"], language, [])
                row["answer_keyword_match"] = any(term in reply.answer.casefold() for term in case["expected"])
                row["answer"] = reply.answer
            except Exception as exc:
                paused = daily_limit(exc)
                row["answer_error"] = ("Daily Groq request limit reached; resume after reset."
                                       if paused else type(exc).__name__)
            row["answer_seconds"] = round(time.perf_counter() - start, 2)
        if "questions" not in row and not paused:
            row.pop("quiz_error", None)
            start = time.perf_counter()
            try:
                quiz = generate_quiz(case["text"], 3)
                questions = quiz.questions
                row["questions"] = [q.model_dump() for q in questions]
                row["valid_questions"] = sum(
                    len(q.options) == 4 and len(set(q.options)) == 4
                    and 0 <= q.correct_index < 4 and q.source_quote in case["text"]
                    for q in questions
                )
                row["question_count"] = len(questions)
            except Exception as exc:
                paused = daily_limit(exc)
                row["quiz_error"] = ("Daily Groq request limit reached; resume after reset."
                                     if paused else type(exc).__name__)
            row["quiz_seconds"] = round(time.perf_counter() - start, 2)
        results.append(row)
    return results


def summarize(rows):
    """Build the report summary from a list of result rows (live or resumed)."""
    return {
        "note": "Keyword matches and structural quiz checks are proxies. Review questions for correctness and pedagogy.",
        "answer_matches": sum(r.get("answer_keyword_match", False) for r in rows),
        "cases": len(rows),
        "completed_cases": sum("answer" in r and "questions" in r for r in rows),
        "valid_questions": sum(r.get("valid_questions", 0) for r in rows),
        "generated_questions": sum(r.get("question_count", 0) for r in rows),
        "by_language": {
            language: {"cases": sum(r["language"] == language for r in rows),
                       "completed": sum(r["language"] == language and "answer" in r and "questions" in r
                                        for r in rows),
                       "keyword_matches": sum(r["language"] == language and r.get("answer_keyword_match", False)
                                              for r in rows)}
            for language in sorted({r["language"] for r in rows})
        },
        "results": rows,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true", help="Send synthetic cases to Groq")
    parser.add_argument("--resume", action="store_true", help="Reuse completed items in the output file")
    parser.add_argument("--dry-run", action="store_true", help="List the offline case set without API calls")
    parser.add_argument("--output", type=Path, default=Path("learning_evaluation.json"))
    args = parser.parse_args()
    if args.dry_run:
        for case in CASES:
            print(f"{case.get('language', 'English'):22} | {case['topic']:22} | "
                  f"{len(case['expected'])} expected term(s)")
        return
    previous = json.loads(args.output.read_text())["results"] if args.resume and args.output.exists() else []
    if not args.live:
        if previous:
            print(json.dumps({k: v for k, v in summarize(previous).items() if k != "results"}, indent=2))
        else:
            print("Use --live to evaluate multilingual synthetic cases with Groq. API usage may incur charges.")
        return
    from helppilot import config
    if not config.GROQ_API_KEY:
        raise SystemExit("GROQ_API_KEY is missing. Set it in .env before running --live.")
    rows = evaluate(previous)
    report = summarize(rows)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2))
    print(json.dumps({k: v for k, v in report.items() if k != "results"}, indent=2))
    print("Report:", args.output)


if __name__ == "__main__":
    main()
