"""Offline mode: runs the whole app with no API key.

* Embeddings: a deterministic hashed bag-of-words vector (keyword similarity).
* Agents: each agent falls back to a transparent rule-based implementation
  (see `offline_*` functions in app/agents/*). The workflow, retrieval,
  citations, guardrails, revision loop and human escalation are identical
  to Gemini mode - only the "reasoning" inside each agent is simpler.
"""
from __future__ import annotations

import hashlib
import math
import re

DIM = 512
_STOP = {
    "the", "a", "an", "and", "or", "to", "of", "in", "on", "is", "it", "my", "i", "for", "with",
    "be", "do", "does", "this", "that", "you", "your", "me", "can", "what", "how", "are", "was",
    "at", "as", "if", "not", "from", "by", "have", "has", "will", "should", "please",
    # domain words that appear everywhere and carry no signal
    "robot", "nimbus", "r7", "vacuum", "section", "see", "use", "any",
}
_NORMALISE = ((r"wi-?fi", "wifi"), (r"e-mail", "email"), (r"re-?charg", "charg"))


def tokens(text: str) -> list[str]:
    text = text.lower()
    for pattern, repl in _NORMALISE:
        text = re.sub(pattern, repl, text)
    return [t for t in re.findall(r"[a-z0-9]+", text) if t not in _STOP]


def _stem(tok: str) -> str:
    for suffix in ("ing", "ed", "es", "s"):
        if len(tok) > 4 and tok.endswith(suffix):
            return tok[: -len(suffix)]
    return tok


def embed_text(text: str) -> list[float]:
    counts = [0.0] * DIM
    for tok in tokens(text):
        counts[int(hashlib.md5(_stem(tok).encode()).hexdigest(), 16) % DIM] += 1.0
    vec = [math.sqrt(c) for c in counts]  # sub-linear term frequency
    norm = math.sqrt(sum(v * v for v in vec)) or 1.0
    return [v / norm for v in vec]


class OfflineLLM:
    """Implements the LLMClient protocol's embedding half; agents detect
    offline mode and use their rule-based path instead of generate_structured."""

    is_offline = True
    model = "offline-rules"
    embed_model = "offline-hash-bow-v2"

    def embed(self, texts: list[str], task_type: str) -> list[list[float]]:
        return [embed_text(t) for t in texts]

    def generate_structured(self, system, prompt, schema, temperature=0.2):  # pragma: no cover
        raise RuntimeError("Offline mode has no generative model; agents use their rule-based path.")
