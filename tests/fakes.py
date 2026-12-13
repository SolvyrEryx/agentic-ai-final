"""Offline stand-ins for Gemini so tests need no API key or network."""
from __future__ import annotations

import hashlib
import math
import re
from collections.abc import Callable
from typing import Any

DIM = 256


def _bag_of_words(text: str) -> list[float]:
    vec = [0.0] * DIM
    for tok in re.findall(r"[a-z0-9]+", text.lower()):
        vec[int(hashlib.md5(tok.encode()).hexdigest(), 16) % DIM] += 1.0
    norm = math.sqrt(sum(v * v for v in vec)) or 1.0
    return [v / norm for v in vec]


class FakeLLM:
    """Hash-based embeddings + scripted structured responses.

    `responders` maps a schema class name to a function(system, prompt) -> instance
    (or dict), so each test decides what each "agent" says.
    """

    def __init__(self, responders: dict[str, Callable[[str, str], Any]] | None = None):
        self.responders = responders or {}
        self.calls: list[tuple[str, str]] = []

    def embed(self, texts: list[str], task_type: str) -> list[list[float]]:
        return [_bag_of_words(t) for t in texts]

    def generate_structured(self, system, prompt, schema, temperature=0.2):
        self.calls.append((schema.__name__, prompt))
        fn = self.responders.get(schema.__name__)
        if fn is None:
            raise AssertionError(f"No fake response scripted for {schema.__name__}")
        out = fn(system, prompt)
        return out if isinstance(out, schema) else schema.model_validate(out)
