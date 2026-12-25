# Legacy HelpPilot customer-support prototype

This folder holds the original customer-support agent (LangGraph + Groq + Chroma)
with a human approval gate for refunds. It is kept for reference and for its
evaluation results in [EVAL_RESULTS.md](../EVAL_RESULTS.md).

Run from the repository root:

```bash
python -m streamlit run legacy/app.py
python legacy/eval.py --limit 5
```

The active application is **UniPilot** (`unipilot/app.py`). The shared
configuration and the legacy agent package remain in `helppilot/`.
