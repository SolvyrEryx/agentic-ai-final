"""Persistent ChromaDB vector store.

Each mode keeps its own index folder (data/chroma/gemini, data/chroma/offline)
because the two embedding spaces are incompatible. A manifest records which
documents and embedding model built an index; `ensure_index()` rebuilds it
automatically on first run or whenever the PDFs change.
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

# Streamlit Cloud / some Linux images ship an sqlite3 too old for Chroma.
try:  # pragma: no cover - platform dependent
    import pysqlite3  # type: ignore

    sys.modules["sqlite3"] = pysqlite3
except ImportError:
    pass

import chromadb

from app.config import DOCS_DIR, get_settings, index_dir
from app.llm import LLMClient, get_llm
from app.rag.ingest import chunk_directory
from app.schemas import Chunk

COLLECTION = "nimbus_support_docs"


def default_index_path() -> Path:
    return index_dir(get_settings().resolved_mode)


def _client(path: Path) -> chromadb.ClientAPI:
    path.mkdir(parents=True, exist_ok=True)
    return chromadb.PersistentClient(path=str(path), settings=chromadb.Settings(anonymized_telemetry=False))


def get_collection(path: Path | None = None):
    return _client(path or default_index_path()).get_or_create_collection(COLLECTION, metadata={"hnsw:space": "cosine"})


def _docs_fingerprint(directory: Path = DOCS_DIR) -> dict[str, str]:
    return {p.name: hashlib.sha256(p.read_bytes()).hexdigest()[:16] for p in sorted(directory.glob("*.pdf"))}


def _embed_model_name(llm: LLMClient) -> str:
    return getattr(llm, "embed_model", type(llm).__name__)


def index_is_stale(llm: LLMClient, directory: Path = DOCS_DIR, path: Path | None = None) -> bool:
    manifest = (path or default_index_path()) / "manifest.json"
    if not manifest.exists():
        return True
    data = json.loads(manifest.read_text(encoding="utf-8"))
    return data.get("docs") != _docs_fingerprint(directory) or data.get("embed_model") != _embed_model_name(llm)


def build_index(directory: Path = DOCS_DIR, path: Path | None = None, llm: LLMClient | None = None) -> list[Chunk]:
    """(Re)build the whole index from the PDFs in `directory`."""
    llm = llm or get_llm()
    path = path or default_index_path()
    chunks = chunk_directory(directory)
    if not chunks:
        raise RuntimeError(f"No PDF text found in {directory}")

    client = _client(path)
    try:
        client.delete_collection(COLLECTION)
    except Exception:
        pass
    collection = client.get_or_create_collection(COLLECTION, metadata={"hnsw:space": "cosine"})

    vectors = llm.embed([c.embedding_text() for c in chunks], task_type="RETRIEVAL_DOCUMENT")
    collection.add(
        ids=[c.chunk_id for c in chunks],
        embeddings=vectors,
        documents=[c.text for c in chunks],
        metadatas=[c.model_dump(exclude={"text", "chunk_id"}) for c in chunks],
    )
    (path / "manifest.json").write_text(
        json.dumps({"embed_model": _embed_model_name(llm), "docs": _docs_fingerprint(directory), "chunks": len(chunks)}, indent=2),
        encoding="utf-8",
    )
    return chunks


def ensure_index(llm: LLMClient | None = None, directory: Path = DOCS_DIR, path: Path | None = None) -> bool:
    """Build the index if missing or stale. Returns True if a build happened."""
    llm = llm or get_llm()
    if index_is_stale(llm, directory, path):
        build_index(directory, path, llm)
        return True
    return False


def index_stats(path: Path | None = None) -> dict[str, int]:
    """Chunk count per document."""
    data = get_collection(path).get(include=["metadatas"])
    stats: dict[str, int] = {}
    for meta in data["metadatas"] or []:
        stats[meta["doc"]] = stats.get(meta["doc"], 0) + 1
    return stats


def term_in_corpus(term: str, path: Path | None = None) -> bool:
    """Exact-term lookup across the whole index (e.g. is error code 'E12' documented?)."""
    import re

    pattern = re.compile(rf"(?<![A-Za-z0-9]){re.escape(term)}(?![A-Za-z0-9])", re.IGNORECASE)
    data = get_collection(path).get(include=["documents", "metadatas"])  # small corpus: a full scan is fine
    return any(
        pattern.search(f"{meta.get('section', '')} {text}")
        for text, meta in zip(data["documents"] or [], data["metadatas"] or [])
    )
