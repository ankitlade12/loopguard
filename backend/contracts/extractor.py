"""Obligation extractor — converts free-text clinical recommendations into HandoffContracts.

Phase 2 lands the LLM-backed implementation. The route handler calls `extract_obligation`,
which delegates to an `LLMClient` (real Anthropic in production, MockLLMClient in tests).
The structured output flows through `messages.parse()` → `ExtractedObligation` → builder
→ `HandoffContract`. No keyword sniffing, no hardcoded contract IDs.
"""

from __future__ import annotations

from datetime import datetime

from backend.contracts.extractor_schema import (
    ExtractedObligation,
    to_handoff_contract,
)
from backend.contracts.llm_client import ExtractorError, LLMClient, get_llm_client
from backend.contracts.schema import HandoffContract


async def extract_obligation(
    *,
    recommendation: str,
    patient_id: str,
    source_agent: str,
    evidence_refs: list[str] | None = None,
    llm: LLMClient | None = None,
    contract_id: str | None = None,
    created_at: datetime | None = None,
) -> HandoffContract:
    """Extract a structured HandoffContract from a free-text recommendation.

    Phase 2 implementation:
    1. Resolve an LLMClient — caller may inject a `MockLLMClient` for tests; otherwise we use
       `get_llm_client()` which currently picks Anthropic.
    2. Call `llm.extract_obligation_structured(...)` — the LLM returns a Pydantic-validated
       `ExtractedObligation` (the SDK's `messages.parse()` handles JSON-shape failures).
    3. Convert via `to_handoff_contract()` — adds contract_id, created_at, and the
       request-supplied patient_id/source_agent/evidence_refs.

    Raises `ExtractorError` if the LLM cannot produce a valid extraction, or if no LLM
    provider is configured. The route handler maps `ExtractorError` to a typed 422.
    """
    refs = list(evidence_refs or [])
    client = llm if llm is not None else get_llm_client()

    extracted: ExtractedObligation = await client.extract_obligation_structured(
        recommendation=recommendation,
        patient_id=patient_id,
        source_agent=source_agent,
        evidence_refs=refs,
    )

    return to_handoff_contract(
        extracted,
        patient_id=patient_id,
        source_agent=source_agent,
        evidence_refs=refs,
        contract_id=contract_id,
        created_at=created_at,
    )


__all__ = ["ExtractorError", "extract_obligation"]
