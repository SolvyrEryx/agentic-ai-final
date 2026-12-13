"""Structured outputs exchanged between the agents.

These schemas are also sent to Gemini as `response_schema`, so they avoid
default values (not all JSON-schema features are accepted by the API).
"""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

Category = Literal[
    "error_code", "hardware", "battery_charging", "connectivity", "warranty_return", "general", "out_of_scope"
]
Demand = Literal["replacement", "refund", "free_repair"]
Verdict = Literal["APPROVE", "REVISE", "ESCALATE"]
IssueKind = Literal[
    "unsupported_promise", "unsupported_claim", "invalid_citation", "missing_citation",
    "conflict", "insufficient_evidence", "other",
]


class TriageResult(BaseModel):
    """Output of the Triage Agent."""

    category: Category = Field(description="Problem class used to route retrieval.")
    product_model: str | None = Field(description="Product model mentioned, e.g. 'Nimbus R7', or null.")
    error_codes: list[str] = Field(description="Error codes mentioned, normalised like 'E5'. Empty if none.")
    purchase_info: str | None = Field(description="Purchase date/age if stated, e.g. '4 months ago', else null.")
    symptoms: str = Field(description="One-sentence summary of the customer's problem.")
    customer_demands: list[Demand] = Field(description="Explicit requests for a replacement, refund or free repair.")
    needs_clarification: bool = Field(description="True only if a key fact is missing to answer at all.")
    clarifying_question: str | None = Field(description="The single question to ask if clarification is needed.")
    search_query: str = Field(description="A concise search query for the documentation.")
    reasoning: str = Field(description="One sentence explaining the classification.")


class TroubleshootingDraft(BaseModel):
    """Output of the Troubleshooting Agent."""

    answer: str = Field(description="Customer-facing answer in Markdown; every factual sentence/step ends with [S#].")
    used_sources: list[int] = Field(description="Source numbers actually cited.")
    limitations: str | None = Field(description="What the documents do not cover or where they disagree, else null.")


class ReviewIssue(BaseModel):
    kind: IssueKind
    detail: str


class ReviewResult(BaseModel):
    """Output of the Policy Reviewer Agent."""

    verdict: Verdict
    issues: list[ReviewIssue]
    feedback_to_troubleshooter: str = Field(description="Concrete correction instructions when verdict is REVISE.")
    escalation_reason: str | None = Field(description="Why a human must review, when verdict is ESCALATE.")
    limitation_for_customer: str | None = Field(description="Plain statement of the limitation to tell the customer.")
