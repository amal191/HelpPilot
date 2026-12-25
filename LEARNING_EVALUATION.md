# UniPilot learning evaluation

## Measured results (English demo run)

Three synthetic study cases were generated using Groq and reviewed with a separate
call to the same model family. These results are a small demonstration, not a
general accuracy guarantee.

- Tutor answers judged correct: 3/3
- Quiz questions reviewed: 9
- Quiz correct: 9/9
- Quiz unambiguous: 9/9
- Quiz grounded: 9/9
- Quiz useful: 9/9
- Mean tutor response time: 0.53 seconds
- Mean quiz generation time: 0.67 seconds

| Topic | Tutor seconds | Quiz seconds |
| --- | ---: | ---: |
| Recursion | 0.92 | 0.56 |
| Fractions | 0.37 | 0.58 |
| Electric circuits | 0.31 | 0.87 |

## Multilingual expansion (in progress)

Nine synthetic cases are defined: three each in English, French and Tunisian
Arabic (Derja). The live run completed the three English cases, then Groq returned
its daily request limit. **French and Tunisian Arabic results remain pending** —
no scores are claimed for them.

Inspect the case set offline (no API key or charges):

```bash
python -m unipilot.evaluate_learning --dry-run
```

With `GROQ_API_KEY` set in `.env`, finish the run and judge every completed case:

```bash
python -m unipilot.evaluate_learning --live --resume --output learning_evaluation_multilingual.json
python -m unipilot.judge_learning learning_evaluation_multilingual.json --output learning_judgment_multilingual.json
```

`--resume` keeps completed rows, so the run can be repeated after a daily limit
resets without re-spending on English cases. To refresh the summary from an
existing report without calling Groq, omit `--live` and keep `--resume`.

## Independent human review rubric

Same-model-family judging is not independent validation. For each completed case,
review the tutor answer and all three quiz questions against the source passage
and record a pass/fail in your review notes:

| Check | Question to answer |
| --- | --- |
| Tutor correctness | Does the answer accurately address the question using only the passage? |
| Tutor language | Is the reply in the requested language/Derja, with natural code switching where appropriate? |
| Quiz correctness | Is the selected `correct_index` the only defensible answer? |
| Quiz ambiguity | Are the three distractors clearly wrong for this passage? |
| Quiz grounding | Is `source_quote` present in the passage and sufficient to justify the answer? |
| Quiz usefulness | Would this question help a student learn the passage's key idea? |

Focus human review on the French and Derja cases and on any item where the
automatic keyword proxy and the model judge disagree. Record the reviewer, date,
and per-case outcome alongside the generated JSON reports (these files are
gitignored so private review notes are not committed accidentally).

## Verification notes

The live dashboard and guided sample journey were reviewed in a browser. The sample
journey reached quiz grading and study-room creation. A synthetic flowchart image
was interpreted by the Groq vision model. Real handwriting and Tunisian code
switching need broader human review. Latency varies with network and service load.

Raw results from the English run are in `learning_evaluation.json` and
`learning_judgment.json` (generated locally, gitignored). No real handwritten
samples were available in the project; the labeled-image evaluator is ready for
user-provided samples.
