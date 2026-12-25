"""Evaluate labeled handwritten whiteboard images with explicit live opt-in."""

import argparse
import base64
from io import BytesIO
import json
from pathlib import Path
import time

from PIL import Image, ImageOps
from pydantic import BaseModel


class DrawingReview(BaseModel):
    labels_correct: bool
    relationships_correct: bool
    answer_useful: bool
    note: str


def image_data(path):
    with Image.open(path) as original:
        image = ImageOps.exif_transpose(original).convert("RGB")
        image.thumbnail((1600, 1600))
        buffer = BytesIO()
        image.save(buffer, format="PNG")
    return "data:image/png;base64," + base64.b64encode(buffer.getvalue()).decode("ascii")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path, help="JSON list of labeled image samples")
    parser.add_argument("--live", action="store_true",
                        help="Send images, questions and reference descriptions to Groq")
    parser.add_argument("--output", type=Path, default=Path("handwriting_evaluation.json"))
    args = parser.parse_args()
    samples = json.loads(args.manifest.read_text())
    if not isinstance(samples, list) or not samples:
        raise SystemExit("Provide a nonempty JSON list of samples.")
    for sample in samples:
        if not all(sample.get(k) for k in ("image", "reference", "question", "language")):
            raise SystemExit("Each sample needs image, reference, question and language.")
        path = args.manifest.parent / sample["image"]
        if not path.is_file():
            raise SystemExit(f"Image not found: {path}")
    if not args.live:
        print(f"Validated {len(samples)} sample paths. Use --live to send them to Groq.")
        return

    from langchain_core.messages import HumanMessage, SystemMessage
    from unipilot.study_room_ai import model, read_drawing

    rows = []
    for sample in samples:
        start = time.perf_counter()
        row = {"image": sample["image"], "language": sample["language"]}
        try:
            answer = read_drawing(
                {"topic": sample.get("topic", "Whiteboard diagram"), "language": sample["language"]},
                sample["question"], image_data(args.manifest.parent / sample["image"]))
            row["vision_seconds"] = round(time.perf_counter() - start, 2)
            row["answer"] = answer
            response = model().invoke([
                SystemMessage(content="Compare the tutor answer with the reference description. "
                              "Return JSON with labels_correct, relationships_correct, answer_useful "
                              "(booleans), and note (string). Judge only what the reference establishes."),
                HumanMessage(content=json.dumps({"reference": sample["reference"],
                    "question": sample["question"], "answer": answer}, ensure_ascii=False)),
            ])
            raw = str(response.content).strip()
            if raw.startswith(chr(96) * 3):
                raw = raw.split("\n", 1)[-1].removesuffix(chr(96) * 3).strip()
            row["review"] = DrawingReview.model_validate(json.loads(raw)).model_dump()
        except Exception as exc:
            row["error"] = type(exc).__name__ + ": " + str(exc)
        rows.append(row)
    reviewed = [r["review"] for r in rows if "review" in r]
    report = {"samples": len(rows), "reviewed": len(reviewed),
              "passes": {k: sum(r[k] for r in reviewed) for k in
                         ("labels_correct", "relationships_correct", "answer_useful")},
              "note": "Model-judged against human reference descriptions. Review manually too.",
              "results": rows}
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2))
    print(json.dumps({k: v for k, v in report.items() if k != "results"}, indent=2))


if __name__ == "__main__":
    main()
