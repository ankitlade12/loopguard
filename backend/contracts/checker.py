"""Deterministic closure checker — rules over FHIR resources.

This module is intentionally rule-based, not LLM-based. The AI extracts the obligation; the
checker verifies whether the FHIR system actually closed the loop. Keeping closure verification
deterministic is what makes LoopGuard's audit receipt defensible.

Inputs:
- A `HandoffContract` (the obligation, with `closure_conditions` and `obligation.due_in_days`)
- A FHIR `Bundle` dict (synthetic for the demo; later phases may swap in a live FHIR client)

Outputs:
- `ClosureCheckResult` with `loop_status`, `days_open`, `missing_events`, `closure_evidence`,
  `risk_level`, `risk_reasons`, `checked_at`

The criteria language used in `ClosureCondition.criteria` is deliberately small and human-readable.
Phase 2 supports four pattern families (see `_evaluate_condition`); Phase 4+ may extend with a
real DSL or Pydantic-modeled criteria objects.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from backend.contracts.schema import (
    ClosureCheckResult,
    ClosureCondition,
    HandoffContract,
    LoopStatus,
    RiskLevel,
)
from backend.fhir.client import FHIRBundleReader

_HIGH_RISK_TRIGGERS = {"abnormal_imaging_result", "critical_lab_value"}
_TASK_ACTIVE_STATUSES = {"requested", "accepted", "in-progress", "completed", "ready"}
_APPOINTMENT_BOOKED_STATUSES = {"booked", "arrived", "fulfilled", "checked-in"}
_COMMUNICATION_DONE_STATUSES = {"completed", "in-progress"}


def check_loop_status(
    contract: HandoffContract,
    bundle: dict[str, Any],
    *,
    now: datetime | None = None,
) -> ClosureCheckResult:
    """Return a deterministic ClosureCheckResult for a contract against a FHIR bundle.

    `now` defaults to UTC current time. Tests pass it in to control date math.
    """
    current_time = now or datetime.now(UTC)
    days_open = max(0, (current_time - contract.created_at).days)
    is_overdue = days_open > contract.obligation.due_in_days

    condition_results = [
        _evaluate_condition(contract, condition, bundle)
        for condition in contract.closure_conditions
    ]
    met_conditions = [r for r in condition_results if r.matched]
    missing_conditions = [r for r in condition_results if not r.matched]

    closure_evidence: list[str] = []
    for result in met_conditions:
        closure_evidence.extend(result.evidence_refs)

    missing_events = [r.missing_message for r in missing_conditions]

    loop_status: LoopStatus
    risk_reasons: list[str] = []

    if not missing_conditions:
        loop_status = "closed"
        risk_reasons.append("All expected closure resources present in FHIR bundle.")
    elif is_overdue:
        loop_status = "open_risk"
        risk_reasons.append(
            f"Follow-up overdue by {days_open - contract.obligation.due_in_days} days "
            f"(due in {contract.obligation.due_in_days}, open {days_open})."
        )
        for missing in missing_conditions:
            risk_reasons.append(missing.missing_message)
        if contract.clinical_trigger.type in _HIGH_RISK_TRIGGERS:
            risk_reasons.append(
                f"Triggering event is {contract.clinical_trigger.type.replace('_', ' ')}."
            )
    elif met_conditions:
        loop_status = "open_pending"
        risk_reasons.append(
            f"Some closure conditions met ({len(met_conditions)}/{len(condition_results)}); "
            f"{len(missing_conditions)} remaining within {contract.obligation.due_in_days}-day window."
        )
    else:
        loop_status = "open_pending"
        risk_reasons.append(
            f"No closure conditions met yet; "
            f"still within {contract.obligation.due_in_days}-day window "
            f"({days_open} days open)."
        )

    risk_level = _score_risk(
        loop_status=loop_status,
        is_overdue=is_overdue,
        missing_count=len(missing_conditions),
        total_count=len(condition_results),
        clinical_trigger_type=contract.clinical_trigger.type,
    )

    return ClosureCheckResult(
        loop_status=loop_status,
        days_open=days_open,
        missing_events=missing_events,
        closure_evidence=closure_evidence,
        risk_level=risk_level,
        risk_reasons=risk_reasons,
        checked_at=current_time,
    )


class _ConditionResult:
    __slots__ = ("evidence_refs", "matched", "missing_message")

    def __init__(self, *, matched: bool, evidence_refs: list[str], missing_message: str) -> None:
        self.matched = matched
        self.evidence_refs = evidence_refs
        self.missing_message = missing_message


def _evaluate_condition(
    contract: HandoffContract,
    condition: ClosureCondition,
    bundle: dict[str, Any],
) -> _ConditionResult:
    """Evaluate a single ClosureCondition against the bundle.

    Supported criteria patterns (case-insensitive matches against `condition.criteria`):

    - "specialty equals X and status is booked" → Appointment with matching specialty.text
      AND status in the booked-equivalent set.
    - "patient contacted" or "communication" → Communication with status in completed/in-progress.
    - "task assigned" or "task completed" → Task with active or completed status.
    - "lab reviewed" or "observation" → Observation with status=final.

    Fallback: any resource of `condition.resource` exists in the bundle.
    """
    criteria_lower = condition.criteria.lower()
    resources = FHIRBundleReader.find_resources(bundle, condition.resource)
    resource_type = condition.resource

    if resource_type == "Appointment":
        specialty = _extract_specialty_filter(criteria_lower) or _extract_specialty_filter(
            (contract.obligation.expected_specialty or "").lower()
        )
        matched_resources = [r for r in resources if _appointment_matches(r, specialty=specialty)]
        return _ConditionResult(
            matched=bool(matched_resources),
            evidence_refs=[f"Appointment/{r['id']}" for r in matched_resources],
            missing_message=(
                "No Appointment found"
                + (f" with specialty {specialty!r}" if specialty else "")
                + " and a booked status."
            ),
        )

    if resource_type == "Communication":
        matched_resources = [
            r for r in resources if r.get("status") in _COMMUNICATION_DONE_STATUSES
        ]
        return _ConditionResult(
            matched=bool(matched_resources),
            evidence_refs=[f"Communication/{r['id']}" for r in matched_resources],
            missing_message="No completed patient Communication found.",
        )

    if resource_type == "Task":
        matched_resources = [r for r in resources if r.get("status") in _TASK_ACTIVE_STATUSES]
        return _ConditionResult(
            matched=bool(matched_resources),
            evidence_refs=[f"Task/{r['id']}" for r in matched_resources],
            missing_message="No active or completed Task found.",
        )

    if resource_type == "Observation":
        matched_resources = [r for r in resources if r.get("status") == "final"]
        return _ConditionResult(
            matched=bool(matched_resources),
            evidence_refs=[f"Observation/{r['id']}" for r in matched_resources],
            missing_message="No finalized Observation found (lab review pending).",
        )

    # Generic fallback: any resource of the requested type exists.
    if resources:
        return _ConditionResult(
            matched=True,
            evidence_refs=[f"{resource_type}/{r.get('id', 'unknown')}" for r in resources],
            missing_message="",
        )
    return _ConditionResult(
        matched=False,
        evidence_refs=[],
        missing_message=f"No {resource_type} resource found in bundle.",
    )


def _extract_specialty_filter(text: str) -> str | None:
    """Pull a single-word specialty out of a criteria string.

    Looks for ``specialty equals X`` or ``specialty is X`` first; falls back to scanning
    a known specialty list. Returns None if nothing matches.
    """
    known_specialties = {
        "pulmonology",
        "cardiology",
        "oncology",
        "endocrinology",
        "neurology",
        "gastroenterology",
        "nephrology",
        "rheumatology",
        "dermatology",
        "primary care",
    }
    if not text:
        return None
    for marker in ("specialty equals ", "specialty is "):
        if marker in text:
            after = text.split(marker, 1)[1]
            specialty = after.split(" and ")[0].split(",")[0].strip().strip('"').strip("'")
            return specialty or None
    for specialty in known_specialties:
        if specialty in text:
            return specialty
    return None


def _appointment_matches(resource: dict[str, Any], *, specialty: str | None) -> bool:
    if resource.get("status") not in _APPOINTMENT_BOOKED_STATUSES:
        return False
    if specialty is None:
        return True
    appointment_specialties = resource.get("specialty", [])
    for entry in appointment_specialties:
        text = (entry.get("text") or "").lower()
        if specialty.lower() in text or text in specialty.lower():
            return True
        for coding in entry.get("coding", []):
            display = (coding.get("display") or "").lower()
            if specialty.lower() in display or display in specialty.lower():
                return True
    return False


def _score_risk(
    *,
    loop_status: LoopStatus,
    is_overdue: bool,
    missing_count: int,
    total_count: int,
    clinical_trigger_type: str,
) -> RiskLevel:
    """Transparent rule-based risk scoring. Mirrors LoopGuard_Project_Idea.md §628."""
    if loop_status == "closed":
        return "low"
    if is_overdue:
        return "high"
    if clinical_trigger_type in _HIGH_RISK_TRIGGERS and missing_count > 0:
        return "medium" if missing_count < total_count else "high"
    if missing_count == total_count:
        return "medium"
    return "medium"
