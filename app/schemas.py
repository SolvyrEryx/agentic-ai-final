"""Shared data models passed between the RAG layer and the agents."""
from __future__ import annotations

from pydantic import BaseModel, Field


class Chunk(BaseModel):
    """One indexed passage of a source document."""

    chunk_id: str
    doc: str            # file name, e.g. Nimbus_R7_User_Manual.pdf
    doc_title: str      # human title, e.g. "Nimbus R7 Robot Vacuum - User Manual"
    doc_type: str       # manual | faq | warranty | bulletin | other
    page: int           # 1-based PDF page number
    section: str        # e.g. "5.2 E3 - Side Brush Stalled"
    text: str

    @property
    def citation(self) -> str:
        return f"{self.doc_title}, p. {self.page}, §{self.section}"

    def embedding_text(self) -> str:
        # Title + section prefix gives the embedding model useful context.
        return f"{self.doc_title}\nSection {self.section}\n{self.text}"


class Evidence(Chunk):
    """A retrieved chunk with its similarity score."""

    score: float = Field(ge=-1.0, le=2.0)
