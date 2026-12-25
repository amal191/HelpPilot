<p align="center">
  <img src="docs/unipilot-banner.svg" alt="UniPilot student workspace" width="100%">
</p>

# UniPilot

> **Start here:** `unipilot/app.py` is the active application. The original
> customer-support prototype lives in `legacy/` (see `legacy/README.md`).

UniPilot is a Streamlit university learning workspace that connects lecture analysis,
multilingual tutoring, practice and collaborative study. It combines a LangGraph
student assistant with Groq-powered learning tools and a local SQLite demo database.

**[Demo walkthrough](docs/DEMO.md)** · [Sample lesson](docs/demo_lesson.txt) ·
[Evaluation results](LEARNING_EVALUATION.md)

## Visual demo

The walkthrough below is an animated sequence of actual local demo screenshots.
It uses fictional or synthetic data. The [short MP4 walkthrough](docs/walkthrough.mp4)
contains the same captured views.

![Animated project walkthrough](docs/walkthrough.gif)

Screenshots · [Learning hub](docs/screenshots/hub.png) · [Learning Journey](docs/screenshots/journey.png)

## What you can explore

| Workspace | What it does |
| --- | --- |
| Learning Journey | Move from a lecture section to a tutor explanation, graded quiz and shared study room. |
| Lecture Detective | Summarize PDF or TXT sections and continue a selected section in the journey. |
| Voice Tutor | Ask by text or recording. Tunisian Arabic and mixed-language responses are best effort. |
| AI Quiz | Generate source-linked questions, review answers and retry. |
| AI Study Room | Join a room, draw on a shared board, discuss a topic and ask the tutor about a captured image. |
| Learning Escape Room | Work through interactive subject puzzles. |
| Student services | View fictional student profiles and courses, and manage support tickets. |

The dashboard shows recorded practice attempts for the selected demo student.
After grading, the journey offers follow-up questions based on the score and missed
questions. Difficulty is requested from the model and has not been independently calibrated.

## How the demo fits together

~~~mermaid
flowchart LR
    L[Lecture PDF or TXT] --> A[Section analysis]
    A --> T[Multilingual tutor]
    T --> Q[Practice quiz]
    Q --> R[Recommended practice]
    Q --> S[Shared study room]
    Q --> D[Progress dashboard]
    S --> V[Optional board snapshot]
    V --> T
~~~

Streamlit renders the workspace. Groq handles model requests. SQLite stores demo
student records, room discussions, board revisions and learning activity. Chroma
and a reranker support retrieval from indexed university documents.

## Quick start

Requirements are Python 3.11 or newer, a Groq API key for AI features, and internet
access for model requests and the first embedding-model download.

From the repository root on macOS or Linux

~~~bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e .
cp -n .env.example .env
~~~

On Windows, activate the environment with

~~~powershell
.venv\Scripts\Activate.ps1
~~~

Create or edit **.env** and set **GROQ_API_KEY** to your own key. Leave existing
local settings in place if you already have a working environment. Optional
**GROQ_VISION_MODEL** selects a Groq image-capable model. LangSmith tracing is
optional and disabled in the example configuration.

Initialize the fictional students and index the included demo handbook

~~~bash
python -m unipilot.setup --index
python -m streamlit run unipilot/app.py
~~~

Open the local URL printed by Streamlit. The sidebar's **Workspace setup** panel
shows whether the key is configured and how many document chunks are indexed.
The first index can take time and download model files. Public Hugging Face models
are downloaded anonymously by default to avoid stale local token errors; set
`UNIPILOT_HF_ANONYMOUS=0` in `.env` if you want to use your cached HF token.
If the student database is empty, the app seeds the demo students on startup.

## Tests

Install the package with test extras and run the suite (no API key needed):

~~~bash
python -m pip install -e ".[test]"
python -m pytest -q
~~~

The same command runs in GitHub Actions on pushes and pull requests.

## Five-minute demo

1. Choose a demo student and open **Learning Journey**.
2. Select **Use sample lesson**, or upload [the demo lesson](docs/demo_lesson.txt).
3. Analyze the section, then request a tutor explanation in your preferred language.
4. Generate and grade the practice quiz. Show the recommended follow-up.
5. Create a study room, draw on the board and select **Capture for tutor**.
6. Ask a question about the captured board, then return to the hub to show progress.

See the [full presenter walkthrough](docs/DEMO.md) for the two-browser collaboration
steps and a fallback when AI access is unavailable.

## Evaluation

Inspect the nine synthetic cases (English, French, Tunisian Arabic) offline

~~~bash
python -m unipilot.evaluate_learning --dry-run
~~~

Generate results with `GROQ_API_KEY` set in `.env`

~~~bash
python -m unipilot.evaluate_learning --live --output learning_evaluation_multilingual.json
python -m unipilot.judge_learning learning_evaluation_multilingual.json --output learning_judgment_multilingual.json
~~~

These commands call Groq and may incur usage charges. The report includes response
times and structural checks. A separate model call assesses correctness,
grounding, ambiguity and usefulness. The same model family generates and judges
answers, so use the [human review rubric](LEARNING_EVALUATION.md) for independent
validation.

To resume after a daily limit resets, reuse the output file with **--resume**

~~~bash
python -m unipilot.evaluate_learning --live --resume --output learning_evaluation_multilingual.json
~~~

The recorded run completed three English cases. French and Tunisian cases remain
pending. See [LEARNING_EVALUATION.md](LEARNING_EVALUATION.md) for measured results
and limitations.

### Handwritten diagrams

No real handwriting samples are bundled. Prepare a JSON list of labeled images,
with **image**, **reference**, **question** and **language** fields. Validate paths
locally with

~~~bash
python -m unipilot.evaluate_handwriting handwriting_manifest.json
~~~

With permission to send the images and reference descriptions to Groq, run

~~~bash
python -m unipilot.evaluate_handwriting handwriting_manifest.json --live --output handwriting_evaluation.json
~~~

Review the model judgments against the original diagrams. In the study room,
captured board images are sent when you submit a tutor question with a snapshot
attached.

## Repository map

~~~text
unipilot/
  app.py                 Student workspace and navigation
  learning_journey.py    Guided learning and progress dashboard
  learning_store.py      Recorded learning activity
  lecture_detective.py   Lecture analysis
  voice_tutor.py         Multilingual tutoring and transcription
  study_quiz.py          Quiz generation and review
  study_room.py          Shared room and whiteboard
  graph.py               University assistant
  knowledge.py           Document retrieval
  evaluate_learning.py   Offline/live multilingual evaluation harness
helppilot/               Legacy support agent + shared configuration
legacy/                  Original customer-support app and eval harness
tests/                   Pytest suite (no API key required)
docs/DEMO.md             Presenter walkthrough
~~~

The original customer-support prototype lives in **legacy/** (start with
`legacy/README.md`); **helppilot/** holds its agent code plus the shared configuration.
Start **unipilot/app.py** for UniPilot.

## Demo boundaries

University records and the included handbook are fictional. Rooms share state
between sessions connected to the same running local app. Speech and vision depend
on available Groq models. Handwriting and Tunisian code switching need broader
human evaluation. The original HelpPilot evaluation in
[EVAL_RESULTS.md](EVAL_RESULTS.md) covers the separate prototype in `legacy/`.

## License

MIT. See [LICENSE](LICENSE) and [ATTRIBUTION.md](ATTRIBUTION.md).
