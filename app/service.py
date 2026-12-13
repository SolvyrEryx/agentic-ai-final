"""Facade used by the Streamlit UI, scripts and tests."""
from __future__ import annotations

import sqlite3
import uuid
from pathlib import Path

from langgraph.types import Command

from app.config import CHECKPOINT_DB
from app.graph import build_graph
from app.llm import LLMClient, get_llm
from app.rag.store import ensure_index
from app.tickets import TicketStore


def _sqlite_checkpointer(path: Path = CHECKPOINT_DB):
    from langgraph.checkpoint.sqlite import SqliteSaver

    path.parent.mkdir(parents=True, exist_ok=True)
    return SqliteSaver(sqlite3.connect(str(path), check_same_thread=False))


class SupportService:
    def __init__(self, llm: LLMClient | None = None, index_path: Path | None = None,
                 checkpointer=None, tickets: TicketStore | None = None):
        self.llm = llm or get_llm()
        self.index_path = index_path
        self.index_rebuilt = ensure_index(self.llm, path=index_path)
        self.tickets = tickets or TicketStore()
        self.graph = build_graph(self.llm, index_path, checkpointer or _sqlite_checkpointer(), self.tickets)
        self.mode = "offline" if getattr(self.llm, "is_offline", False) else "gemini"

    @staticmethod
    def _config(thread_id: str) -> dict:
        return {"configurable": {"thread_id": thread_id}}

    def _result(self, thread_id: str, out: dict) -> dict:
        return {**out, "thread_id": thread_id, "awaiting_human": "__interrupt__" in out}

    def ask(self, query: str, demo_overpromise: bool = False) -> dict:
        thread_id = uuid.uuid4().hex
        out = self.graph.invoke({"query": query, "demo_overpromise": demo_overpromise, "trace": []},
                                self._config(thread_id))
        return self._result(thread_id, out)

    def resolve(self, thread_id: str, action: str, reviewer: str, text: str = "") -> dict:
        """Resume an escalated run with the human decision: action = approve | edit | reject."""
        if action not in {"approve", "edit", "reject"}:
            raise ValueError(f"Unknown action {action!r}")
        out = self.graph.invoke(Command(resume={"action": action, "text": text, "reviewer": reviewer}),
                                self._config(thread_id))
        ticket = self.tickets.by_thread(thread_id)
        if ticket:
            status = {"approve": "approved", "edit": "edited", "reject": "rejected"}[action]
            self.tickets.resolve(ticket["id"], status, out.get("final_answer", ""), reviewer)
        return self._result(thread_id, out)

    def state(self, thread_id: str) -> dict:
        return self.graph.get_state(self._config(thread_id)).values
