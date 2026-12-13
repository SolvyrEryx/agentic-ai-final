"""Typed settings for FixPilot.

Values come from (highest priority first): environment variables, a local `.env`
file, then Streamlit secrets (when running on Streamlit Community Cloud).
No secret has a default value, so nothing sensitive ever lives in the repo.
"""
from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"
DOCS_DIR = ROOT_DIR / "sample_documents"
CHROMA_DIR = DATA_DIR / "chroma"          # one sub-folder per mode: chroma/gemini, chroma/offline
CHECKPOINT_DB = DATA_DIR / "checkpoints.sqlite"
TICKETS_FILE = DATA_DIR / "tickets.json"


def index_dir(mode: str) -> Path:
    return CHROMA_DIR / mode

_SECRET_KEYS = (
    "GEMINI_API_KEY", "GEMINI_MODEL", "EMBED_MODEL", "TOP_K", "MIN_SCORE",
    "OFFLINE_MIN_SCORE", "MAX_REVISIONS", "APP_PASSWORD", "SESSION_REQUEST_CAP", "LLM_MODE",
)
_PLACEHOLDER_KEYS = {"", "your-gemini-api-key-here", "changeme"}


def _load_streamlit_secrets() -> None:
    """Copy Streamlit secrets into env vars (only those not already set)."""
    try:
        import streamlit as st

        secrets = st.secrets  # raises if no secrets.toml exists
        for key in _SECRET_KEYS:
            if key in secrets and key not in os.environ:
                os.environ[key] = str(secrets[key])
    except Exception:  # no Streamlit, or no secrets file - fine
        pass


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=ROOT_DIR / ".env", env_file_encoding="utf-8", extra="ignore"
    )

    # auto = Gemini when a real key is configured, otherwise offline mode
    llm_mode: str = Field(default="auto", alias="LLM_MODE")
    gemini_api_key: SecretStr | None = Field(default=None, alias="GEMINI_API_KEY")
    gemini_model: str = Field(default="gemini-3.8-flash", alias="GEMINI_MODEL")
    embed_model: str = Field(default="gemini-embedding-001", alias="EMBED_MODEL")
    top_k: int = Field(default=6, alias="TOP_K")
    min_score: float = Field(default=0.55, alias="MIN_SCORE")
    offline_min_score: float = Field(default=0.15, alias="OFFLINE_MIN_SCORE")
    max_revisions: int = Field(default=2, alias="MAX_REVISIONS")
    app_password: SecretStr | None = Field(default=None, alias="APP_PASSWORD")
    session_request_cap: int = Field(default=25, alias="SESSION_REQUEST_CAP")

    @property
    def has_api_key(self) -> bool:
        if not self.gemini_api_key:
            return False
        return self.gemini_api_key.get_secret_value().strip().lower() not in _PLACEHOLDER_KEYS

    @property
    def resolved_mode(self) -> str:
        """'gemini' or 'offline'."""
        mode = self.llm_mode.strip().lower()
        if mode == "offline":
            return "offline"
        if mode == "gemini":
            return "gemini"
        return "gemini" if self.has_api_key else "offline"

    @property
    def active_min_score(self) -> float:
        return self.min_score if self.resolved_mode == "gemini" else self.offline_min_score


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    _load_streamlit_secrets()
    return Settings()
