"""Pydantic models for the LoopGuard contract domain.

Three primitives surface in the API and dashboard: HandoffContract (the obligation),
ClosureCheckResult (the verification), AuditReceipt (the defensible trail). Every model is
strict-validated and serializes cleanly to JSON for both HTTP responses and MCP tool outputs.
"""

from __future__ import annotations

from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

ClinicalTriggerType = Literal[
    "abnormal_imaging_result",
    "critical_lab_value",
    "discharge_recommendation",
    "specialist_referral",
    "postpartum_follow_up",
]

ObligationType = Literal[
    "specialist_follow_up",
    "lab_review",
    "patient_communication",
    "appointment_booking",
    "task_assignment",
]

OwnerRole = Literal[
    "care_coordinator",
    "primary_care",
    "specialist",
    "patient_communication_agent",
]

LoopStatus = Literal["closed", "open_risk", "open_pending"]
RiskLevel = Literal["low", "medium", "high"]


class ClinicalTrigger(BaseModel):
    """The clinical event that created the obligation (e.g., abnormal CT, critical lab)."""

    model_config = ConfigDict(extra="forbid")

    type: ClinicalTriggerType
    description: str = Field(..., min_length=1)
    evidence: list[str] = Field(
        default_factory=list,
        description="FHIR resource references like 'DiagnosticReport/ct-chest-001'.",
    )

    @field_validator("evidence")
    @classmethod
    def _evidence_refs_well_formed(cls, value: list[str]) -> list[str]:
        for ref in value:
            if "/" not in ref:
                raise ValueError(
                    f"Evidence reference must be in 'ResourceType/id' form, got: {ref!r}"
                )
        return value


class Obligation(BaseModel):
    """The structured next-step obligation extracted from the source agent's recommendation."""

    model_config = ConfigDict(extra="forbid")

    type: ObligationType
    description: str = Field(..., min_length=1)
    expected_fhir_resource: str = Field(..., min_length=1)
    expected_specialty: str | None = None
    due_in_days: Annotated[int, Field(ge=0, le=365)]
    owner: OwnerRole


class ClosureCondition(BaseModel):
    """A human-readable rule that, if satisfied by FHIR resources, proves the loop closed."""

    model_config = ConfigDict(extra="forbid")

    resource: str = Field(..., min_length=1)
    criteria: str = Field(..., min_length=1)


class EscalationPlan(BaseModel):
    """How the loop is escalated when overdue."""

    model_config = ConfigDict(extra="forbid")

    risk_level_if_overdue: RiskLevel
    route_to: str = Field(..., min_length=1)
    message: str = Field(..., min_length=1)


class HandoffContract(BaseModel):
    """The trackable obligation LoopGuard creates from an agent's recommendation."""

    model_config = ConfigDict(extra="forbid")

    contract_id: str = Field(..., min_length=1)
    patient_id: str = Field(..., min_length=1)
    created_by_agent: str = Field(..., min_length=1)
    created_at: datetime
    clinical_trigger: ClinicalTrigger
    obligation: Obligation
    closure_conditions: list[ClosureCondition]
    escalation: EscalationPlan


class ClosureCheckResult(BaseModel):
    """The verification outcome — what was found, what's missing, and the resulting risk."""

    model_config = ConfigDict(extra="forbid")

    loop_status: LoopStatus
    days_open: Annotated[int, Field(ge=0)]
    missing_events: list[str] = Field(default_factory=list)
    closure_evidence: list[str] = Field(default_factory=list)
    risk_level: RiskLevel
    risk_reasons: list[str] = Field(default_factory=list)
    checked_at: datetime


class AuditReceipt(BaseModel):
    """The defensible record of what was recommended, checked, missing, and escalated."""

    model_config = ConfigDict(extra="forbid")

    contract_id: str = Field(..., min_length=1)
    source_agent: str = Field(..., min_length=1)
    trigger_evidence: list[str]
    expected_closure: str = Field(..., min_length=1)
    actual_closure: str | None
    status: LoopStatus
    escalated: bool
    checked_at: datetime


class CreateContractRequest(BaseModel):
    """Inbound payload for POST /api/contracts."""

    model_config = ConfigDict(extra="forbid")

    patient_id: str = Field(..., min_length=1)
    source_agent: str = Field(..., min_length=1)
    recommendation: str = Field(..., min_length=1)
    evidence_refs: list[str] = Field(default_factory=list)


class EscalateRequest(BaseModel):
    """Inbound payload for POST /api/contracts/{id}/escalate."""

    model_config = ConfigDict(extra="forbid")

    risk_level: RiskLevel
    route_to: str = Field(..., min_length=1)


class EscalateResponse(BaseModel):
    """Outbound payload for POST /api/contracts/{id}/escalate."""

    model_config = ConfigDict(extra="forbid")

    escalation_status: Literal["sent", "queued", "failed"]
    assigned_to: str
    message: str
