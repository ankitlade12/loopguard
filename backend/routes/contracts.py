"""POST /api/contracts and GET /api/contracts/{id} — LLM-backed obligation extraction.

The route delegates to `extract_obligation`, which calls the configured LLMClient. Tests
override `get_llm_client` via FastAPI's dependency_overrides to inject a `MockLLMClient`,
keeping the test suite hermetic.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException

from backend.contracts.extractor import extract_obligation
from backend.contracts.llm_client import ExtractorError, LLMClient, get_llm_client
from backend.contracts.schema import CreateContractRequest, HandoffContract
from backend.contracts.store import contract_store

router = APIRouter(prefix="/api/contracts", tags=["contracts"])


@router.post("", response_model=HandoffContract, status_code=201)
async def create_contract(
    req: CreateContractRequest,
    llm: LLMClient = Depends(get_llm_client),
) -> HandoffContract:
    """Create a HandoffContract from a free-text clinical recommendation.

    The LLM extracts the obligation structure; deterministic code stamps the contract_id and
    created_at. If the LLM cannot produce a valid extraction (no provider configured, refusal,
    repeated schema failure), we return 422 — never silently fall back to a stub.
    """
    try:
        contract = await extract_obligation(
            recommendation=req.recommendation,
            patient_id=req.patient_id,
            source_agent=req.source_agent,
            evidence_refs=req.evidence_refs,
            llm=llm,
        )
    except ExtractorError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    contract_store.create(contract)
    return contract


@router.get("/{contract_id}", response_model=HandoffContract)
async def get_contract(contract_id: str) -> HandoffContract:
    contract = contract_store.get(contract_id)
    if contract is None:
        raise HTTPException(status_code=404, detail=f"Contract not found: {contract_id}")
    return contract


@router.get("", response_model=list[HandoffContract])
async def list_contracts() -> list[HandoffContract]:
    return contract_store.list_all()
