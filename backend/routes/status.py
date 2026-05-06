"""GET /api/contracts/{id}/status — runs the deterministic closure checker against a FHIR bundle.

The optional ``as_of`` query param lets demo runs simulate time having passed since the
contract was created. Without it, ``check_loop_status`` uses the wall clock. The canonical
demo backdates by 21 days so the red 'open_risk' state emerges naturally from the 14-day
due window having lapsed — no hardcoded statuses anywhere.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Literal

from fastapi import APIRouter, HTTPException

from backend.contracts.checker import check_loop_status
from backend.contracts.schema import ClosureCheckResult
from backend.contracts.store import contract_store
from backend.fhir.client import bundle_reader

router = APIRouter(prefix="/api/contracts", tags=["status"])

BundleName = Literal[
    "open",
    "closed",
    "partial",
    "critical_lab_open",
    "critical_lab_closed",
    "postpartum_open",
    "postpartum_closed",
]


@router.get("/{contract_id}/status", response_model=ClosureCheckResult)
async def get_status(
    contract_id: str,
    bundle: BundleName = "open",
    as_of_days_after_creation: int | None = None,
) -> ClosureCheckResult:
    contract = contract_store.get(contract_id)
    if contract is None:
        raise HTTPException(status_code=404, detail=f"Contract not found: {contract_id}")
    fhir_bundle = bundle_reader.load_bundle(bundle)

    now: datetime | None = None
    if as_of_days_after_creation is not None:
        now = contract.created_at + timedelta(days=as_of_days_after_creation)
        if now.tzinfo is None:
            now = now.replace(tzinfo=UTC)

    result = check_loop_status(contract, fhir_bundle, now=now)
    contract_store.update_status(contract_id, result)
    return result
