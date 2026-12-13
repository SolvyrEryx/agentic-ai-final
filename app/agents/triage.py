"""Agent 1 - Triage Agent: classifies the problem and extracts key facts."""
from __future__ import annotations

import json
import re

from app.agents.models import TriageResult
from app.agents.prompts import TRIAGE_SYSTEM
from app.llm import LLMClient, is_offline

_CODE = re.compile(r"(?<![A-Za-z0-9])[Ee]\s?-?(\d{1,2})(?![A-Za-z0-9])")
_ERROR_WORD = re.compile(r"\berror\s*(?:code\s*)?#?\s*(\d{1,2})\b", re.IGNORECASE)
_PURCHASE = re.compile(
    r"(\b\d+\s*(day|week|month|year)s?\s*(ago|old)\b|\b(bought|purchased|got)\b[^.?!]*?\b(ago|last|in|on|since)\b[^.?!]*"
    r"|\b(last|this)\s+(week|month|year)\b|\b(19|20)\d{2}\b)",
    re.IGNORECASE,
)
_DEMANDS = {
    "replacement": re.compile(r"\b(replace|replacement|new (one|unit|robot|device)|swap|exchange)\b", re.IGNORECASE),
    "refund": re.compile(r"\b(refund|money back|reimburse)", re.IGNORECASE),
    "free_repair": re.compile(r"\b(free repair|repair (it )?for free|fix (it )?for free|free of charge)\b", re.IGNORECASE),
}
_CATEGORY_WORDS = [
    ("warranty_return", r"warrant|covered|coverage|guarantee|refund|replace|return|rma|spill|water damage|liquid|dropped|broke"),
    ("battery_charging", r"batter|charg|dock|runtime|power adapter"),
    ("connectivity", r"wi-?fi|wireless|\bapp\b|offline|connect|pair|router|network|5 ?ghz"),
    ("hardware", r"brush|wheel|noise|loud|filter|map|dustbin|bumper|sensor|suction|stuck|click|grind|carpet|cleaning"),
    ("general", r"\br7\b|nimbus|robot|vacuum|hoover"),
]
_COVERAGE_Q = re.compile(r"warrant|covered|coverage|guarantee", re.IGNORECASE)


def offline_triage(query: str) -> TriageResult:
    codes = sorted({f"E{int(n)}" for n in _CODE.findall(query) + _ERROR_WORD.findall(query)}, key=lambda c: int(c[1:]))
    demands = [d for d, pat in _DEMANDS.items() if pat.search(query)]
    purchase = _PURCHASE.search(query)
    purchase_info = purchase.group(0).strip() if purchase else None

    if codes:
        category, why = "error_code", f"Customer reports error code(s) {', '.join(codes)}."
    else:
        category, why = "out_of_scope", "No Nimbus R7 product terms found."
        for cat, pattern in _CATEGORY_WORDS:
            if re.search(pattern, query, re.IGNORECASE):
                category, why = cat, f"Matched {cat.replace('_', ' ')} keywords."
                break

    needs = category == "warranty_return" and purchase_info is None and bool(_COVERAGE_Q.search(query))
    return TriageResult(
        category=category,
        product_model="Nimbus R7" if re.search(r"\br7\b|nimbus", query, re.IGNORECASE) else None,
        error_codes=codes,
        purchase_info=purchase_info,
        symptoms=query.strip()[:200],
        customer_demands=demands,
        needs_clarification=needs,
        clarifying_question=(
            "To check your warranty coverage I need to know when you bought the robot (approximate date "
            "or how many months ago) and whether you have proof of purchase. Could you tell me?"
        ) if needs else None,
        search_query=" ".join(codes + [query.strip()]),
        reasoning=why + (" Warranty question without a purchase date." if needs else ""),
    )


def run_triage(query: str, llm: LLMClient) -> TriageResult:
    if is_offline(llm):
        return offline_triage(query)
    result = llm.generate_structured(TRIAGE_SYSTEM, f"Customer message:\n\"\"\"\n{query}\n\"\"\"", TriageResult, temperature=0.0)
    # Deterministic safety net: never lose an error code the customer typed.
    found = offline_triage(query).error_codes
    result.error_codes = sorted(set(result.error_codes) | set(found), key=lambda c: int(c[1:]) if c[1:].isdigit() else 0)
    if result.error_codes and result.category in ("general", "hardware"):
        result.category = "error_code"
    return result


def triage_summary(t: TriageResult) -> str:
    return json.dumps(t.model_dump(exclude={"reasoning"}), ensure_ascii=False)
