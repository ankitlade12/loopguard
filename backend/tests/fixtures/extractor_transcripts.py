"""Recorded LLM responses for the obligation extractor tests.

Each entry is what `messages.parse()` would return for the corresponding recommendation,
already validated as `ExtractedObligation`. The MockLLMClient matches by substring, so the
dict keys are the substrings that uniquely identify each transcript.
"""

from __future__ import annotations

from backend.contracts.extractor_schema import (
    ExtractedClosureCondition,
    ExtractedObligation,
)

LUNG_NODULE = ExtractedObligation(
    clinical_trigger_type="abnormal_imaging_result",
    clinical_trigger_description="Suspicious pulmonary nodule on CT chest",
    obligation_type="specialist_follow_up",
    obligation_description="Book pulmonology appointment",
    expected_fhir_resource="Appointment",
    expected_specialty="pulmonology",
    due_in_days=14,
    owner_role="care_coordinator",
    closure_conditions=[
        ExtractedClosureCondition(
            resource="Appointment",
            criteria="Appointment specialty equals pulmonology and status is booked",
        ),
        ExtractedClosureCondition(
            resource="Communication",
            criteria="Patient contacted about follow-up plan",
        ),
    ],
    escalation_risk_level="high",
    escalation_route_to="Care Coordinator Agent",
    escalation_message="Pulmonology follow-up has not been scheduled within expected window.",
)


CRITICAL_LAB = ExtractedObligation(
    clinical_trigger_type="critical_lab_value",
    clinical_trigger_description="Critical hyperkalemia (potassium 6.8 mmol/L)",
    obligation_type="lab_review",
    obligation_description="Clinician reviews critical lab and acts on the finding",
    expected_fhir_resource="Task",
    expected_specialty=None,
    due_in_days=1,
    owner_role="primary_care",
    closure_conditions=[
        ExtractedClosureCondition(
            resource="Task",
            criteria="Task assigned and status is at least in-progress for the lab review",
        ),
        ExtractedClosureCondition(
            resource="Communication",
            criteria="Patient or proxy notified about the critical result",
        ),
    ],
    escalation_risk_level="high",
    escalation_route_to="Care Coordinator Agent",
    escalation_message="Critical lab result remains unreviewed beyond the 24-hour window.",
)


DISCHARGE_CARDIOLOGY = ExtractedObligation(
    clinical_trigger_type="discharge_recommendation",
    clinical_trigger_description="Post-discharge cardiology follow-up",
    obligation_type="appointment_booking",
    obligation_description="Book cardiology follow-up appointment",
    expected_fhir_resource="Appointment",
    expected_specialty="cardiology",
    due_in_days=7,
    owner_role="care_coordinator",
    closure_conditions=[
        ExtractedClosureCondition(
            resource="Appointment",
            criteria="Appointment specialty equals cardiology and status is booked",
        ),
    ],
    escalation_risk_level="medium",
    escalation_route_to="Care Coordinator Agent",
    escalation_message="Discharge cardiology follow-up has not been scheduled within 7 days.",
)


GENERIC_ENDOCRINOLOGY = ExtractedObligation(
    clinical_trigger_type="specialist_referral",
    clinical_trigger_description="Endocrinology referral for diabetes management",
    obligation_type="specialist_follow_up",
    obligation_description="Book endocrinology appointment",
    expected_fhir_resource="Appointment",
    expected_specialty="endocrinology",
    due_in_days=30,
    owner_role="care_coordinator",
    closure_conditions=[
        ExtractedClosureCondition(
            resource="Appointment",
            criteria="Appointment specialty equals endocrinology and status is booked",
        ),
    ],
    escalation_risk_level="medium",
    escalation_route_to="Care Coordinator Agent",
    escalation_message="Endocrinology follow-up has not been scheduled within 30 days.",
)


DEFAULT_TRANSCRIPTS: dict[str, ExtractedObligation] = {
    "pulmonology": LUNG_NODULE,
    "lung": LUNG_NODULE,
    "nodule": LUNG_NODULE,
    "potassium": CRITICAL_LAB,
    "hyperkalemia": CRITICAL_LAB,
    "critical lab": CRITICAL_LAB,
    "cardiology": DISCHARGE_CARDIOLOGY,
    "discharge": DISCHARGE_CARDIOLOGY,
    "endocrinology": GENERIC_ENDOCRINOLOGY,
}
