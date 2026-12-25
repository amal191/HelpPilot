"""HelpPilot — an AI customer-support agent (LangGraph + Groq + Chroma)."""

# The embedding and reranker models are public, so by default we download them
# anonymously. A stale token file in ~/.cache/huggingface can otherwise make public
# downloads fail with a 401. Set HF_TOKEN (or HUGGING_FACE_HUB_TOKEN) to use your own
# token, or UNIPILOT_HF_ANONYMOUS=0 to keep the default Hugging Face token lookup.
# This has to run before huggingface_hub is imported (langchain_groq imports it),
# so it lives at the top of the package __init__.
import os as _os
from pathlib import Path as _Path

_anonymous = _os.getenv("UNIPILOT_HF_ANONYMOUS", "1").strip().lower() in {
    "1", "true", "yes", "on",
}

if _anonymous and not (_os.getenv("HF_TOKEN") or _os.getenv("HUGGING_FACE_HUB_TOKEN")):
    _os.environ.setdefault(
        "HF_TOKEN_PATH",
        str(_Path(__file__).resolve().parent.parent / "data" / ".hf_no_token"),
    )
    _os.environ.setdefault("HF_HUB_DISABLE_IMPLICIT_TOKEN", "1")
    # Anonymous download is intentional, so hide the "set a HF_TOKEN" warning.
    import logging as _logging

    _logging.getLogger("huggingface_hub").setLevel(_logging.ERROR)

__version__ = "0.1.0"
