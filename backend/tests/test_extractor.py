"""Tests for the LLM-backed obligation extractor.

Uses recorded ExtractedObligation transcripts (see `backend/tests/fixtures/extractor_transcripts.py`)
delivered through `MockLLMClient`. No live LLM calls — these tests run hermetically.
"""

from __future__ import annotations

from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient

from backend.contracts.extractor import extract_obligation
from backend.contracts.extractor_schema import (
    ExtractedClosureCondition,
    ExtractedObligation,
    to_handoff_contract,
)
from backend.contracts.llm_client import ExtractorError, MockLLMClient, get_llm_client
from backend.tests.fixtures.extractor_transcripts import (
    CRITICAL_LAB,
    LUNG_NODULE,
)

_LUNG_NODULE_RECOMMENDATION = (
    "Suspicious pulmonary nodule on CT chest. Pulmonology follow-up recommended within 14 days."
)
_CRITICAL_LAB_RECOMMENDATION = (
    "Critical potassium 6.8 mmol/L (hyperkalemia). Clinician must review and address."
)
_DISCHARGE_RECOMMENDATION = (
    "Patient discharged today. Cardiology follow-up appointment within 7 days."
)
_ENDOCRINOLOGY_RECOMMENDATION = (
    "Refer patient to endocrinology for new-onset type 2 diabetes management."
)


@pytest.mark.contract
class TestExtractorWithRecordedTranscripts:
    async def test_lung_nodule_extracts_pulmonology_follow_up(
        self, mock_llm: MockLLMClient
    ) -> None:
        contract = await extract_obligation(
            recommendation=_LUNG_NODULE_RECOMMENDATION,
            patient_id="synthetic-patient-123",
            source_agent="Radiology Follow-Up Agent",
            evidence_refs=["DiagnosticReport/ct-chest-001"],
            llm=mock_llm,
        )
        assert mock_llm.call_count == 1
        assert contract.patient_id == "synthetic-patient-123"
        assert contract.created_by_agent == "Radiology Follow-Up Agent"
        assert contract.clinical_trigger.type == "abnormal_imaging_result"
        assert contract.obligation.type == "specialist_follow_up"
        assert contract.obligation.expected_specialty == "pulmonology"
        assert contract.obligation.due_in_days == 14
        assert contract.obligation.owner == "care_coordinator"
        assert contract.escalation.risk_level_if_overdue == "high"
        assert contract.contract_id.startswith("loop-contract-")

    async def test_critical_lab_extracts_lab_review(self, mock_llm: MockLLMClient) -> None:
        contract = await extract_obligation(
            recommendation=_CRITICAL_LAB_RECOMMENDATION,
            patient_id="synthetic-patient-456",
            source_agent="Lab Review Agent",
            evidence_refs=["Observation/potassium-001"],
            llm=mock_llm,
        )
        assert contract.clinical_trigger.type == "critical_lab_value"
        assert contract.obligation.type == "lab_review"
        assert contract.obligation.due_in_days == 1
        assert contract.obligation.owner == "primary_care"
        assert contract.escalation.risk_level_if_overdue == "high"
        # Closure conditions came from the recorded transcript
        resource_types = {c.resource for c in contract.closure_conditions}
        assert resource_types == {"Task", "Communication"}

    async def test_discharge_extracts_cardiology_appointment(self, mock_llm: MockLLMClient) -> None:
        contract = await extract_obligation(
            recommendation=_DISCHARGE_RECOMMENDATION,
            patient_id="synthetic-patient-789",
            source_agent="Discharge Agent",
            evidence_refs=[],
            llm=mock_llm,
        )
        assert contract.clinical_trigger.type == "discharge_recommendation"
        assert contract.obligation.type == "appointment_booking"
        assert contract.obligation.expected_specialty == "cardiology"
        assert contract.obligation.due_in_days == 7
        assert contract.escalation.risk_level_if_overdue == "medium"

    async def test_unknown_recommendation_raises_extractor_error(
        self, mock_llm: MockLLMClient
    ) -> None:
        # MockLLMClient raises when no canned transcript matches; in production this would be
        # an LLM refusal or repeated schema failure routed through the same exception.
        with pytest.raises(ExtractorError):
            await extract_obligation(
                recommendation="Patient asks about parking validation.",
                patient_id="synthetic-patient-000",
                source_agent="Front Desk Agent",
                evidence_refs=[],
                llm=mock_llm,
            )

    async def test_evidence_refs_are_propagated(self, mock_llm: MockLLMClient) -> None:
        contract = await extract_obligation(
            recommendation=_ENDOCRINOLOGY_RECOMMENDATION,
            patient_id="synthetic-patient-456",
            source_agent="PCP Agent",
            evidence_refs=[
                "Observation/hba1c-001",
                "Observation/fasting-glucose-001",
            ],
            llm=mock_llm,
        )
        assert contract.clinical_trigger.evidence == [
            "Observation/hba1c-001",
            "Observation/fasting-glucose-001",
        ]


@pytest.mark.unit
class TestToHandoffContractBuilder:
    def test_round_trip_preserves_extracted_fields(self) -> None:
        contract = to_handoff_contract(
            LUNG_NODULE,
            patient_id="synthetic-patient-123",
            source_agent="Radiology Follow-Up Agent",
            evidence_refs=["DiagnosticReport/ct-chest-001"],
            contract_id="loop-contract-fixed",
            created_at=datetime(2026, 5, 4, 10, 15, tzinfo=UTC),
        )
        assert contract.contract_id == "loop-contract-fixed"
        assert contract.clinical_trigger.description == LUNG_NODULE.clinical_trigger_description
        assert contract.obligation.expected_specialty == "pulmonology"
        assert contract.escalation.message == LUNG_NODULE.escalation_message
        assert len(contract.closure_conditions) == 2

    def test_uuid_contract_id_when_unspecified(self) -> None:
        contract = to_handoff_contract(
            CRITICAL_LAB,
            patient_id="synthetic-patient-456",
            source_agent="Lab Review Agent",
            evidence_refs=["Observation/potassium-001"],
        )
        assert contract.contract_id.startswith("loop-contract-")
        assert len(contract.contract_id) > len("loop-contract-")

    def test_round_trip_via_pydantic_json(self) -> None:
        # The ExtractedObligation must JSON round-trip cleanly so transcripts can be persisted
        # to disk in future phases without losing precision.
        as_json = LUNG_NODULE.model_dump(mode="json")
        round_tripped = ExtractedObligation.model_validate(as_json)
        assert round_tripped == LUNG_NODULE


@pytest.mark.unit
class TestExtractedObligationValidation:
    def test_due_in_days_negative_rejected(self) -> None:
        with pytest.raises(ValueError):
            ExtractedObligation(
                clinical_trigger_type="abnormal_imaging_result",
                clinical_trigger_description="x",
                obligation_type="specialist_follow_up",
                obligation_description="x",
                expected_fhir_resource="Appointment",
                expected_specialty="pulmonology",
                due_in_days=-1,
                owner_role="care_coordinator",
                closure_conditions=[
                    ExtractedClosureCondition(resource="Appointment", criteria="x"),
                ],
                escalation_risk_level="high",
                escalation_route_to="Care Coordinator Agent",
                escalation_message="x",
            )

    def test_invalid_owner_role_rejected(self) -> None:
        with pytest.raises(ValueError):
            ExtractedObligation(
                clinical_trigger_type="abnormal_imaging_result",
                clinical_trigger_description="x",
                obligation_type="specialist_follow_up",
                obligation_description="x",
                expected_fhir_resource="Appointment",
                expected_specialty="pulmonology",
                due_in_days=14,
                owner_role="receptionist",
                closure_conditions=[
                    ExtractedClosureCondition(resource="Appointment", criteria="x"),
                ],
                escalation_risk_level="high",
                escalation_route_to="Care Coordinator Agent",
                escalation_message="x",
            )

    def test_empty_closure_conditions_rejected(self) -> None:
        with pytest.raises(ValueError):
            ExtractedObligation(
                clinical_trigger_type="abnormal_imaging_result",
                clinical_trigger_description="x",
                obligation_type="specialist_follow_up",
                obligation_description="x",
                expected_fhir_resource="Appointment",
                expected_specialty="pulmonology",
                due_in_days=14,
                owner_role="care_coordinator",
                closure_conditions=[],
                escalation_risk_level="high",
                escalation_route_to="Care Coordinator Agent",
                escalation_message="x",
            )


@pytest.mark.integration
class TestRouteUsesExtractor:
    def test_post_canonical_recommendation_runs_through_extractor(
        self, client: TestClient, mock_llm: MockLLMClient
    ) -> None:
        resp = client.post(
            "/api/contracts",
            json={
                "patient_id": "synthetic-patient-123",
                "source_agent": "Radiology Follow-Up Agent",
                "recommendation": _LUNG_NODULE_RECOMMENDATION,
                "evidence_refs": ["DiagnosticReport/ct-chest-001"],
            },
        )
        assert resp.status_code == 201
        body = resp.json()
        assert body["obligation"]["expected_specialty"] == "pulmonology"
        assert body["obligation"]["due_in_days"] == 14
        # Mock LLM was actually invoked (no keyword fallback path)
        assert mock_llm.call_count == 1
        assert mock_llm.last_recommendation == _LUNG_NODULE_RECOMMENDATION

    def test_post_unrecognized_recommendation_returns_422(
        self, client: TestClient, mock_llm: MockLLMClient
    ) -> None:
        resp = client.post(
            "/api/contracts",
            json={
                "patient_id": "synthetic-patient-000",
                "source_agent": "Front Desk Agent",
                "recommendation": "Schedule a parking validation review.",
            },
        )
        assert resp.status_code == 422
        assert mock_llm.call_count == 1


@pytest.mark.unit
class TestGetLlmClient:
    def test_get_llm_client_raises_without_api_key(self) -> None:
        from backend import config

        original_key = config.settings.anthropic_api_key
        config.settings.anthropic_api_key = None
        try:
            with pytest.raises(ExtractorError):
                get_llm_client()
        finally:
            config.settings.anthropic_api_key = original_key
