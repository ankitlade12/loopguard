"""Schema for the LLM's structured obligation-extraction output.

The LLM returns a flat ExtractedObligation that we validate against this Pydantic model. A
separate `to_handoff_contract()` builder converts the extraction into a full HandoffContract
(adding contract_id, created_at, and the request-supplied patient_id/source_agent/evidence).

Keeping the LLM's output schema decoupled from HandoffContract means we can change the
external contract shape (or add audit fields) without re-prompting.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Annotated
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field

from backend.contracts.schema import (
    ClinicalTrigger,
    ClinicalTriggerType,
    ClosureCondition,
    EscalationPlan,
    HandoffContract,
    Obligation,
    ObligationType,
    OwnerRole,
    RiskLevel,
)


class ExtractedClosureCondition(BaseModel):
    """Mirrors ClosureCondition without extra='forbid' so the LLM can be slightly verbose."""

    model_config = ConfigDict(extra="ignore")

    resource: str = Field(..., min_length=1, description="FHIR resource type, e.g. 'Appointment'.")
    criteria: str = Field(..., min_length=1, description="Human-readable rule that proves closure.")


class ExtractedObligation(BaseModel):
    """The LLM's structured output. Flat so the model can produce it in one pass."""

    model_config = ConfigDict(extra="ignore")

    clinical_trigger_type: ClinicalTriggerType = Field(
        ..., description="Category of clinical event that created the obligation."
    )
    clinical_trigger_description: str = Field(
        ...,
        min_length=1,
        description="One-sentence summary of the trigger (e.g. 'Suspicious pulmonary nodule on CT chest').",
    )
    obligation_type: ObligationType = Field(..., description="Category of next-step obligation.")
    obligation_description: str = Field(
        ...,
        min_length=1,
        description="What needs to happen next (e.g. 'Book pulmonology appointment').",
    )
    expected_fhir_resource: str = Field(
        ...,
        min_length=1,
        description="The single FHIR resource that proves closure (Appointment / Task / Communication / Observation).",
    )
    expected_specialty: str | None = Field(
        default=None,
        description="Medical specialty if applicable (e.g. 'pulmonology'); null otherwise.",
    )
    due_in_days: Annotated[int, Field(ge=0, le=365)] = Field(
        ..., description="Days from contract creation by which closure must occur."
    )
    owner_role: OwnerRole = Field(
        ..., description="Which downstream agent or human role is accountable."
    )
    closure_conditions: list[ExtractedClosureCondition] = Field(
        ...,
        min_length=1,
        description="One or more rules that, if satisfied by FHIR resources, prove closure.",
    )
    escalation_risk_level: RiskLevel = Field(
        ..., description="Severity if the loop remains open past due_in_days."
    )
    escalation_route_to: str = Field(
        ...,
        min_length=1,
        description="Downstream agent or role to notify on escalation (e.g. 'Care Coordinator Agent').",
    )
    escalation_message: str = Field(
        ...,
        min_length=1,
        description="One-sentence escalation message in the voice of LoopGuard.",
    )


def to_handoff_contract(
    extracted: ExtractedObligation,
    *,
    patient_id: str,
    source_agent: str,
    evidence_refs: list[str],
    contract_id: str | None = None,
    created_at: datetime | None = None,
) -> HandoffContract:
    """Convert an ExtractedObligation + request context into a full HandoffContract."""
    return HandoffContract(
        contract_id=contract_id or _generate_contract_id(),
        patient_id=patient_id,
        created_by_agent=source_agent,
        created_at=created_at or datetime.now(UTC),
        clinical_trigger=ClinicalTrigger(
            type=extracted.clinical_trigger_type,
            description=extracted.clinical_trigger_description,
            evidence=evidence_refs,
        ),
        obligation=Obligation(
            type=extracted.obligation_type,
            description=extracted.obligation_description,
            expected_fhir_resource=extracted.expected_fhir_resource,
            expected_specialty=extracted.expected_specialty,
            due_in_days=extracted.due_in_days,
            owner=extracted.owner_role,
        ),
        closure_conditions=[
            ClosureCondition(resource=c.resource, criteria=c.criteria)
            for c in extracted.closure_conditions
        ],
        escalation=EscalationPlan(
            risk_level_if_overdue=extracted.escalation_risk_level,
            route_to=extracted.escalation_route_to,
            message=extracted.escalation_message,
        ),
    )


def _generate_contract_id() -> str:
    return f"loop-contract-{uuid4().hex[:6]}"
