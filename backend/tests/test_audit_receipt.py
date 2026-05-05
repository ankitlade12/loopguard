"""Tests for the audit receipt builder + GET /api/contracts/{id}/audit-receipt route."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient

from backend.contracts.audit_receipt import build_audit_receipt
from backend.contracts.schema import (
    ClinicalTrigger,
    ClosureCheckResult,
    ClosureCondition,
    EscalationPlan,
    HandoffContract,
    Obligation,
)
from backend.contracts.store import contract_store

_LUNG_NODULE_RECOMMENDATION = (
    "Suspicious pulmonary nodule on CT chest. Pulmonology follow-up recommended within 14 days."
)
_CONTRACT_ID = "loop-contract-fixed"
_NOW = datetime(2026, 5, 4, 12, 0, tzinfo=UTC)


def _build_contract() -> HandoffContract:
    return HandoffContract(
        contract_id=_CONTRACT_ID,
        patient_id="synthetic-patient-123",
        created_by_agent="Radiology Follow-Up Agent",
        created_at=_NOW,
        clinical_trigger=ClinicalTrigger(
            type="abnormal_imaging_result",
            description="Suspicious pulmonary nodule on CT chest",
            evidence=["DiagnosticReport/ct-chest-001"],
        ),
        obligation=Obligation(
            type="specialist_follow_up",
            description="Book pulmonology appointment",
            expected_fhir_resource="Appointment",
            expected_specialty="pulmonology",
            due_in_days=14,
            owner="care_coordinator",
        ),
        closure_conditions=[
            ClosureCondition(
                resource="Appointment",
                criteria="Appointment specialty equals pulmonology and status is booked",
            ),
        ],
        escalation=EscalationPlan(
            risk_level_if_overdue="high",
            route_to="Care Coordinator Agent",
            message="Pulmonology follow-up overdue.",
        ),
    )


@pytest.mark.unit
class TestBuildAuditReceipt:
    def test_no_status_yet_returns_open_pending(self) -> None:
        contract = _build_contract()
        receipt = build_audit_receipt(contract, status=None, escalated=False)
        assert receipt.contract_id == _CONTRACT_ID
        assert receipt.source_agent == "Radiology Follow-Up Agent"
        assert receipt.trigger_evidence == ["DiagnosticReport/ct-chest-001"]
        assert "Appointment" in receipt.expected_closure
        assert "pulmonology" in receipt.expected_closure
        assert "14 days" in receipt.expected_closure
        assert receipt.actual_closure is None
        assert receipt.status == "open_pending"
        assert receipt.escalated is False

    def test_open_risk_status_with_escalation(self) -> None:
        contract = _build_contract()
        status = ClosureCheckResult(
            loop_status="open_risk",
            days_open=21,
            missing_events=["No Appointment found"],
            closure_evidence=[],
            risk_level="high",
            risk_reasons=["Follow-up overdue"],
            checked_at=_NOW,
        )
        receipt = build_audit_receipt(contract, status, escalated=True)
        assert receipt.status == "open_risk"
        assert receipt.actual_closure is None
        assert receipt.escalated is True

    def test_closed_status_uses_first_closure_evidence_as_actual(self) -> None:
        contract = _build_contract()
        status = ClosureCheckResult(
            loop_status="closed",
            days_open=5,
            missing_events=[],
            closure_evidence=[
                "Appointment/pulm-appointment-001",
                "Communication/patient-message-001",
            ],
            risk_level="low",
            risk_reasons=["All closure conditions met."],
            checked_at=_NOW,
        )
        receipt = build_audit_receipt(contract, status, escalated=True)
        assert receipt.status == "closed"
        assert receipt.actual_closure == "Appointment/pulm-appointment-001"
        assert receipt.escalated is True


def _create_canonical_contract_via_route(client: TestClient) -> str:
    resp = client.post(
        "/api/contracts",
        json={
            "patient_id": "synthetic-patient-123",
            "source_agent": "Radiology Follow-Up Agent",
            "recommendation": _LUNG_NODULE_RECOMMENDATION,
            "evidence_refs": ["DiagnosticReport/ct-chest-001"],
        },
    )
    assert resp.status_code == 201, resp.text
    contract_id: str = resp.json()["contract_id"]
    return contract_id


@pytest.mark.integration
class TestAuditReceiptRoute:
    def test_full_lifecycle_round_trip(self, client: TestClient) -> None:
        # 1. Create the canonical contract via the LLM-extractor route (mocked)
        contract_id = _create_canonical_contract_via_route(client)

        # 2. First receipt — no checks yet, no escalation
        receipt_resp = client.get(f"/api/contracts/{contract_id}/audit-receipt")
        assert receipt_resp.status_code == 200
        receipt = receipt_resp.json()
        assert receipt["status"] == "open_pending"
        assert receipt["escalated"] is False
        assert receipt["actual_closure"] is None

        # 3. Run open-loop check at 21 days
        client.get(f"/api/contracts/{contract_id}/status?bundle=open&as_of_days_after_creation=21")

        # 4. Escalate
        client.post(
            f"/api/contracts/{contract_id}/escalate",
            json={"risk_level": "high", "route_to": "Care Coordinator Agent"},
        )

        # 5. Receipt now reflects open_risk + escalated
        receipt_resp = client.get(f"/api/contracts/{contract_id}/audit-receipt")
        receipt = receipt_resp.json()
        assert receipt["status"] == "open_risk"
        assert receipt["escalated"] is True
        assert receipt["actual_closure"] is None

        # 6. Re-check against closed bundle
        client.get(f"/api/contracts/{contract_id}/status?bundle=closed")

        # 7. Receipt now shows closed with FHIR evidence
        receipt_resp = client.get(f"/api/contracts/{contract_id}/audit-receipt")
        receipt = receipt_resp.json()
        assert receipt["status"] == "closed"
        assert receipt["escalated"] is True
        assert receipt["actual_closure"] is not None
        assert receipt["actual_closure"].startswith("Appointment/")

    def test_unknown_contract_404(self, client: TestClient) -> None:
        resp = client.get("/api/contracts/does-not-exist/audit-receipt")
        assert resp.status_code == 404


@pytest.mark.integration
class TestEscalationFlagPersistence:
    def test_escalation_flag_starts_false_and_flips_true(self, client: TestClient) -> None:
        contract_id = _create_canonical_contract_via_route(client)
        assert contract_store.is_escalated(contract_id) is False
        client.post(
            f"/api/contracts/{contract_id}/escalate",
            json={"risk_level": "high", "route_to": "Care Coordinator Agent"},
        )
        assert contract_store.is_escalated(contract_id) is True
