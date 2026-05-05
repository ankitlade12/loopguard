"""POST /api/contracts/{id}/escalate — Phase 1 stub.

Phase 6 plugs the LLM-backed escalation message generator and the actual A2A routing into this
endpoint. For Phase 1 we accept the request, validate the contract exists, and return a typed
acknowledgement.
"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException

from backend.contracts.schema import EscalateRequest, EscalateResponse
from backend.contracts.store import contract_store

router = APIRouter(prefix="/api/contracts", tags=["escalate"])


@router.post("/{contract_id}/escalate", response_model=EscalateResponse)
async def escalate(contract_id: str, req: EscalateRequest) -> EscalateResponse:
    contract = contract_store.get(contract_id)
    if contract is None:
        raise HTTPException(status_code=404, detail=f"Contract not found: {contract_id}")
    contract_store.mark_escalated(contract_id)
    return EscalateResponse(
        escalation_status="sent",
        assigned_to=req.route_to,
        message=(
            f"Escalation routed for contract {contract_id}: "
            f"{contract.obligation.description} (risk={req.risk_level})."
        ),
    )
