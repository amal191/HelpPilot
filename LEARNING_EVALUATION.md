# UniPilot learning evaluation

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

## Verification notes

The live dashboard and guided sample journey were reviewed in a browser. The sample
journey reached quiz grading and study-room creation. A synthetic flowchart image
was interpreted by the Groq vision model. Real handwriting and Tunisian code
switching need broader human review. Latency varies with network and service load.

Raw results are in learning_evaluation.json and learning_judgment.json.

## Multilingual expansion

Nine synthetic cases are now defined, with three each in English, French and Tunisian Arabic. The live run completed the three English cases, then Groq returned its daily request limit. French and Tunisian results remain pending. Resume after the limit resets using the README commands.

No real handwritten samples were available in the project. The labeled-image evaluator is ready for user-provided samples.
