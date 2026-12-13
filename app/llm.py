"""Thin Gemini wrapper used by every agent and by the vector store.

Kept behind a small interface (`LLMClient`) so tests can swap in a fake client
and run without an API key or network access.
"""
from __future__ import annotations

from typing import Protocol, TypeVar

from pydantic import BaseModel
from tenacity import retry, retry_if_exception, stop_after_attempt, wait_exponential

from app.config import get_settings

T = TypeVar("T", bound=BaseModel)


class LLMClient(Protocol):
    def generate_structured(self, system: str, prompt: str, schema: type[T], temperature: float = 0.2) -> T: ...

    def embed(self, texts: list[str], task_type: str) -> list[list[float]]: ...


class MissingAPIKeyError(RuntimeError):
    pass


def _is_retryable(exc: BaseException) -> bool:
    """Retry on rate limits (429) and transient server errors (5xx)."""
    code = getattr(exc, "code", None) or getattr(exc, "status_code", None)
    if isinstance(code, int):
        return code == 429 or code >= 500
    text = str(exc).lower()
    return any(s in text for s in ("429", "resource_exhausted", "unavailable", "deadline", "timeout"))


_retry = retry(
    retry=retry_if_exception(_is_retryable),
    wait=wait_exponential(multiplier=2, min=2, max=40),
    stop=stop_after_attempt(6),
    reraise=True,
)


class GeminiClient:
    def __init__(self, api_key: str | None = None, model: str | None = None, embed_model: str | None = None):
        from google import genai

        settings = get_settings()
        key = api_key or (settings.gemini_api_key.get_secret_value() if settings.has_api_key else None)
        if not key:
            raise MissingAPIKeyError(
                "GEMINI_API_KEY is not set. Add it to .env (local) or to Streamlit secrets (cloud)."
            )
        self._client = genai.Client(api_key=key)
        self.model = model or settings.gemini_model
        self.embed_model = embed_model or settings.embed_model

    @_retry
    def generate_structured(self, system: str, prompt: str, schema: type[T], temperature: float = 0.2) -> T:
        from google.genai import types

        response = self._client.models.generate_content(
            model=self.model,
            contents=prompt,
            config=types.GenerateContentConfig(
                system_instruction=system,
                temperature=temperature,
                response_mime_type="application/json",
                response_schema=schema,
            ),
        )
        if isinstance(response.parsed, schema):
            return response.parsed
        return schema.model_validate_json(response.text)

    @_retry
    def _embed_batch(self, texts: list[str], task_type: str) -> list[list[float]]:
        from google.genai import types

        result = self._client.models.embed_content(
            model=self.embed_model,
            contents=texts,
            config=types.EmbedContentConfig(task_type=task_type),
        )
        return [list(e.values) for e in result.embeddings]

    def embed(self, texts: list[str], task_type: str) -> list[list[float]]:
        vectors: list[list[float]] = []
        for i in range(0, len(texts), 50):  # stay well under per-request limits
            vectors.extend(self._embed_batch(texts[i : i + 50], task_type))
        return vectors


_default_client: LLMClient | None = None


def get_llm() -> LLMClient:
    """Gemini client when a real key is configured, otherwise the offline client."""
    global _default_client
    if _default_client is None:
        if get_settings().resolved_mode == "gemini":
            _default_client = GeminiClient()
        else:
            from app.offline import OfflineLLM

            _default_client = OfflineLLM()
    return _default_client


def is_offline(llm: LLMClient) -> bool:
    return bool(getattr(llm, "is_offline", False))


def describe(llm: LLMClient) -> str:
    return f"{getattr(llm, 'model', 'unknown')} / {getattr(llm, 'embed_model', 'unknown')}"


def set_llm(client: LLMClient | None) -> None:
    """Override the shared client (used by tests and the scenario runner)."""
    global _default_client
    _default_client = client
