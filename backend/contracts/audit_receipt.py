"""Audit receipt builder.

Pure function: contract + latest closure status + escalation flag → AuditReceipt. No I/O.
The receipt is the defensible trail every demo run produces — it answers "what was recommended,
what was checked, what was missing, and what was escalated."
"""

from __future__ import annotations

from datetime import UTC, datetime

from backend.contracts.schema import AuditReceipt, ClosureCheckResult, HandoffContract


def build_audit_receipt(
    contract: HandoffContract,
    status: ClosureCheckResult | None,
    *,
    escalated: bool,
) -> AuditReceipt:
    """Build an AuditReceipt from a contract, its latest closure check, and escalation state.

    If `status` is None (the contract was created but never checked), the receipt reflects
    `open_pending` with `actual_closure=None` — useful for the Devpost video's first frame.
    """
    expected_closure = _format_expected_closure(contract)
    if status is None:
        return AuditReceipt(
            contract_id=contract.contract_id,
            source_agent=contract.created_by_agent,
            trigger_evidence=list(contract.clinical_trigger.evidence),
            expected_closure=expected_closure,
            actual_closure=None,
            status="open_pending",
            escalated=escalated,
            checked_at=datetime.now(UTC),
        )

    actual_closure = status.closure_evidence[0] if status.closure_evidence else None

    return AuditReceipt(
        contract_id=contract.contract_id,
        source_agent=contract.created_by_agent,
        trigger_evidence=list(contract.clinical_trigger.evidence),
        expected_closure=expected_closure,
        actual_closure=actual_closure,
        status=status.loop_status,
        escalated=escalated,
        checked_at=status.checked_at,
    )


def _format_expected_closure(contract: HandoffContract) -> str:
    """Render the obligation's expected closure as a single human-readable string."""
    parts = [contract.obligation.expected_fhir_resource]
    if contract.obligation.expected_specialty:
        parts.append(f"({contract.obligation.expected_specialty})")
    parts.append(f"within {contract.obligation.due_in_days} days")
    return " ".join(parts)
