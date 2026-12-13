import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import os  # noqa: E402

os.environ["LLM_MODE"] = "offline"  # tests never call a real API

from fakes import FakeLLM  # noqa: E402


@pytest.fixture(scope="session")
def fake_index(tmp_path_factory):
    """A throwaway Chroma index built from the real sample PDFs with fake embeddings."""
    from app.config import DOCS_DIR
    from app.rag.store import build_index

    path = tmp_path_factory.mktemp("chroma")
    llm = FakeLLM()
    chunks = build_index(DOCS_DIR, path=path, llm=llm)
    return path, llm, chunks
