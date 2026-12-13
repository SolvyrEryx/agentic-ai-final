"""Human-review ticket queue (a small JSON file; swap for a database in production)."""
from __future__ import annotations

import json
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path

from app.config import TICKETS_FILE

_LOCK = threading.Lock()


class TicketStore:
    def __init__(self, path: Path = TICKETS_FILE):
        self.path = path

    def _load(self) -> list[dict]:
        if not self.path.exists():
            return []
        try:
            return json.loads(self.path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            return []

    def _save(self, tickets: list[dict]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(tickets, indent=2, ensure_ascii=False), encoding="utf-8")

    def all(self) -> list[dict]:
        with _LOCK:
            return sorted(self._load(), key=lambda t: t["created_at"], reverse=True)

    def pending(self) -> list[dict]:
        return [t for t in self.all() if t["status"] == "pending"]

    def get(self, ticket_id: str) -> dict | None:
        return next((t for t in self.all() if t["id"] == ticket_id), None)

    def by_thread(self, thread_id: str) -> dict | None:
        return next((t for t in self.all() if t["thread_id"] == thread_id), None)

    def create(self, thread_id: str, **fields) -> dict:
        with _LOCK:
            tickets = self._load()
            existing = next((t for t in tickets if t["thread_id"] == thread_id), None)
            if existing:  # idempotent: a re-run of the node must not duplicate tickets
                return existing
            ticket = {
                "id": f"T-{uuid.uuid4().hex[:6].upper()}",
                "thread_id": thread_id,
                "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "status": "pending",
                **fields,
            }
            tickets.append(ticket)
            self._save(tickets)
            return ticket

    def resolve(self, ticket_id: str, status: str, resolution_text: str, reviewer: str) -> dict | None:
        with _LOCK:
            tickets = self._load()
            for t in tickets:
                if t["id"] == ticket_id:
                    t.update(status=status, resolution_text=resolution_text, reviewer=reviewer,
                             resolved_at=datetime.now(timezone.utc).isoformat(timespec="seconds"))
                    self._save(tickets)
                    return t
        return None
