"""GET /api/contracts/{id}/audit-receipt — defensible record of a contract's lifecycle."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException

from backend.contracts.audit_receipt import build_audit_receipt
from backend.contracts.schema import AuditReceipt
from backend.contracts.store import contract_store

router = APIRouter(prefix="/api/contracts", tags=["audit"])


@router.get("/{contract_id}/audit-receipt", response_model=AuditReceipt)
async def get_audit_receipt(contract_id: str) -> AuditReceipt:
    contract = contract_store.get(contract_id)
    if contract is None:
        raise HTTPException(status_code=404, detail=f"Contract not found: {contract_id}")
    status = contract_store.get_status(contract_id)
    escalated = contract_store.is_escalated(contract_id)
    return build_audit_receipt(contract, status, escalated=escalated)
