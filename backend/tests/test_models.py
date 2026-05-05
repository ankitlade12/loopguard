"""Round-trip and validation tests for the LoopGuard Pydantic models."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

import pytest
from pydantic import ValidationError

from backend.contracts.schema import (
    AuditReceipt,
    ClinicalTrigger,
    ClosureCheckResult,
    ClosureCondition,
    CreateContractRequest,
    EscalateRequest,
    EscalateResponse,
    EscalationPlan,
    HandoffContract,
    Obligation,
)
from backend.fhir.resources import (
    FHIRAppointment,
    FHIRBundle,
    FHIRBundleEntry,
    FHIRCommunication,
    FHIRDiagnosticReport,
    FHIRPatient,
    FHIRServiceRequest,
)

_HTEST_TAG = {
    "system": "http://terminology.hl7.org/CodeSystem/v3-ActReason",
    "code": "HTEST",
    "display": "test health data",
}


def _canonical_handoff_contract_dict() -> dict[str, Any]:
    return {
        "contract_id": "loop-contract-001",
        "patient_id": "synthetic-patient-123",
        "created_by_agent": "Radiology Follow-Up Agent",
        "created_at": "2026-05-04T10:15:00+00:00",
        "clinical_trigger": {
            "type": "abnormal_imaging_result",
            "description": "Suspicious pulmonary nodule on CT chest",
            "evidence": ["DiagnosticReport/ct-chest-001"],
        },
        "obligation": {
            "type": "specialist_follow_up",
            "description": "Book pulmonology appointment",
            "expected_fhir_resource": "Appointment",
            "expected_specialty": "pulmonology",
            "due_in_days": 14,
            "owner": "care_coordinator",
        },
        "closure_conditions": [
            {
                "resource": "Appointment",
                "criteria": "Appointment specialty equals pulmonology and status is booked",
            },
            {
                "resource": "Communication",
                "criteria": "Patient contacted about follow-up plan",
            },
        ],
        "escalation": {
            "risk_level_if_overdue": "high",
            "route_to": "Care Coordinator Agent",
            "message": "Pulmonology follow-up has not been scheduled within expected window.",
        },
    }


@pytest.mark.unit
class TestHandoffContractRoundTrip:
    def test_round_trip_preserves_canonical_contract(self) -> None:
        original = _canonical_handoff_contract_dict()
        contract = HandoffContract.model_validate(original)
        round_tripped = contract.model_dump(mode="json")
        # Ensure the round-tripped contract is consistent with the original after re-parse.
        assert HandoffContract.model_validate(round_tripped) == contract
        assert contract.contract_id == "loop-contract-001"
        assert contract.obligation.due_in_days == 14
        assert contract.escalation.risk_level_if_overdue == "high"

    def test_evidence_reference_must_be_resource_slash_id(self) -> None:
        bad = _canonical_handoff_contract_dict()
        bad["clinical_trigger"]["evidence"] = ["malformed-no-slash"]
        with pytest.raises(ValidationError):
            HandoffContract.model_validate(bad)

    def test_due_in_days_negative_rejected(self) -> None:
        bad = _canonical_handoff_contract_dict()
        bad["obligation"]["due_in_days"] = -1
        with pytest.raises(ValidationError):
            HandoffContract.model_validate(bad)

    def test_invalid_obligation_type_rejected(self) -> None:
        bad = _canonical_handoff_contract_dict()
        bad["obligation"]["type"] = "not_a_real_obligation"
        with pytest.raises(ValidationError):
            HandoffContract.model_validate(bad)

    def test_invalid_owner_rejected(self) -> None:
        bad = _canonical_handoff_contract_dict()
        bad["obligation"]["owner"] = "billing_department"
        with pytest.raises(ValidationError):
            HandoffContract.model_validate(bad)

    def test_extra_top_level_fields_rejected(self) -> None:
        bad = _canonical_handoff_contract_dict()
        bad["unexpected_field"] = "value"
        with pytest.raises(ValidationError):
            HandoffContract.model_validate(bad)


@pytest.mark.unit
class TestSubModels:
    def test_clinical_trigger_minimal(self) -> None:
        trigger = ClinicalTrigger(
            type="critical_lab_value",
            description="Potassium 6.8 mmol/L",
            evidence=["Observation/potassium-001"],
        )
        assert trigger.type == "critical_lab_value"

    def test_obligation_due_in_days_upper_bound(self) -> None:
        with pytest.raises(ValidationError):
            Obligation(
                type="specialist_follow_up",
                description="x",
                expected_fhir_resource="Appointment",
                due_in_days=400,
                owner="care_coordinator",
            )

    def test_closure_condition_requires_non_empty_strings(self) -> None:
        with pytest.raises(ValidationError):
            ClosureCondition(resource="", criteria="x")
        with pytest.raises(ValidationError):
            ClosureCondition(resource="Appointment", criteria="")

    def test_escalation_plan_invalid_risk_level(self) -> None:
        with pytest.raises(ValidationError):
            EscalationPlan(risk_level_if_overdue="catastrophic", route_to="x", message="y")


@pytest.mark.unit
class TestClosureCheckResult:
    def test_open_risk_round_trip(self) -> None:
        result = ClosureCheckResult(
            loop_status="open_risk",
            days_open=21,
            missing_events=["No Appointment found"],
            closure_evidence=[],
            risk_level="high",
            risk_reasons=["Follow-up overdue by 7 days"],
            checked_at=datetime.now(UTC),
        )
        assert ClosureCheckResult.model_validate(result.model_dump(mode="json")) == result

    def test_negative_days_open_rejected(self) -> None:
        with pytest.raises(ValidationError):
            ClosureCheckResult(
                loop_status="closed",
                days_open=-1,
                risk_level="low",
                checked_at=datetime.now(UTC),
            )

    def test_invalid_loop_status_rejected(self) -> None:
        with pytest.raises(ValidationError):
            ClosureCheckResult(
                loop_status="vibing",
                days_open=0,
                risk_level="low",
                checked_at=datetime.now(UTC),
            )


@pytest.mark.unit
class TestAuditReceipt:
    def test_round_trip(self) -> None:
        receipt = AuditReceipt(
            contract_id="loop-contract-001",
            source_agent="Radiology Follow-Up Agent",
            trigger_evidence=["DiagnosticReport/ct-chest-001"],
            expected_closure="Appointment/pulmonology",
            actual_closure=None,
            status="open_risk",
            escalated=True,
            checked_at=datetime.now(UTC),
        )
        assert AuditReceipt.model_validate(receipt.model_dump(mode="json")) == receipt


@pytest.mark.unit
class TestRequestResponseModels:
    def test_create_contract_request_minimal(self) -> None:
        req = CreateContractRequest(
            patient_id="synthetic-patient-123",
            source_agent="Radiology Follow-Up Agent",
            recommendation="Pulmonology follow-up recommended within 14 days",
        )
        assert req.evidence_refs == []

    def test_escalate_request_response(self) -> None:
        req = EscalateRequest(risk_level="high", route_to="Care Coordinator Agent")
        resp = EscalateResponse(
            escalation_status="sent",
            assigned_to=req.route_to,
            message="Pulmonology follow-up overdue.",
        )
        assert resp.escalation_status == "sent"


@pytest.mark.unit
class TestFHIRResources:
    def test_patient_with_htest_tag(self) -> None:
        patient = FHIRPatient.model_validate(
            {
                "resourceType": "Patient",
                "id": "synthetic-patient-123",
                "name": [{"given": ["Maya"], "family": "Thompson"}],
                "meta": {"tag": [_HTEST_TAG]},
            }
        )
        assert patient.id == "synthetic-patient-123"
        assert patient.meta is not None
        assert patient.meta.tag[0].code == "HTEST"

    def test_diagnostic_report_minimal(self) -> None:
        report = FHIRDiagnosticReport.model_validate(
            {
                "resourceType": "DiagnosticReport",
                "id": "ct-chest-001",
                "status": "final",
                "code": {"text": "CT Chest"},
                "conclusion": "Suspicious pulmonary nodule.",
                "subject": {"reference": "Patient/synthetic-patient-123"},
                "meta": {"tag": [_HTEST_TAG]},
            }
        )
        assert report.conclusion is not None
        assert "nodule" in report.conclusion

    def test_service_request_with_reason_reference(self) -> None:
        sr = FHIRServiceRequest.model_validate(
            {
                "resourceType": "ServiceRequest",
                "id": "pulmonology-referral-001",
                "status": "active",
                "intent": "order",
                "code": {"text": "Pulmonology referral"},
                "reasonReference": [{"reference": "DiagnosticReport/ct-chest-001"}],
                "subject": {"reference": "Patient/synthetic-patient-123"},
            }
        )
        assert sr.reasonReference[0].reference == "DiagnosticReport/ct-chest-001"

    def test_appointment_specialty(self) -> None:
        appt = FHIRAppointment.model_validate(
            {
                "resourceType": "Appointment",
                "id": "pulm-appointment-001",
                "status": "booked",
                "specialty": [{"text": "pulmonology"}],
                "participant": [
                    {
                        "actor": {"reference": "Patient/synthetic-patient-123"},
                        "status": "accepted",
                    }
                ],
            }
        )
        assert appt.status == "booked"
        assert appt.specialty[0].text == "pulmonology"

    def test_communication_payload(self) -> None:
        comm = FHIRCommunication.model_validate(
            {
                "resourceType": "Communication",
                "id": "patient-message-001",
                "status": "completed",
                "subject": {"reference": "Patient/synthetic-patient-123"},
                "recipient": [{"reference": "Patient/synthetic-patient-123"}],
                "payload": [{"contentString": "Reminder: pulmonology appointment booked."}],
            }
        )
        assert comm.status == "completed"

    def test_bundle_entry_round_trip(self) -> None:
        bundle = FHIRBundle(
            entry=[
                FHIRBundleEntry(resource={"resourceType": "Patient", "id": "x"}),
                FHIRBundleEntry(resource={"resourceType": "Appointment", "id": "y"}),
            ]
        )
        assert len(bundle.entry) == 2
        round_tripped = FHIRBundle.model_validate(bundle.model_dump(mode="json"))
        assert round_tripped == bundle
