"""Golden tests for the deterministic closure checker.

These tests are the demo's safety net: they encode every state transition the dashboard's
red-to-green moment relies on. The checker is deterministic, so the assertions are exact.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from backend.contracts.checker import check_loop_status
from backend.contracts.schema import (
    ClinicalTrigger,
    ClosureCondition,
    EscalationPlan,
    HandoffContract,
    Obligation,
)
from backend.fhir.client import FHIRBundleReader

_NOW_REFERENCE = datetime(2026, 5, 4, 12, 0, tzinfo=UTC)


def _build_contract(
    *,
    trigger_type: str = "abnormal_imaging_result",
    obligation_type: str = "specialist_follow_up",
    expected_specialty: str | None = "pulmonology",
    due_in_days: int = 14,
    closure_conditions: list[ClosureCondition] | None = None,
    created_at: datetime | None = None,
) -> HandoffContract:
    if closure_conditions is None:
        closure_conditions = [
            ClosureCondition(
                resource="Appointment",
                criteria="Appointment specialty equals pulmonology and status is booked",
            ),
            ClosureCondition(
                resource="Communication",
                criteria="Patient contacted about follow-up plan",
            ),
        ]
    return HandoffContract(
        contract_id="test-contract",
        patient_id="synthetic-patient-123",
        created_by_agent="Radiology Follow-Up Agent",
        created_at=created_at or _NOW_REFERENCE,
        clinical_trigger=ClinicalTrigger(
            type=trigger_type,
            description="Test trigger",
            evidence=["DiagnosticReport/ct-chest-001"],
        ),
        obligation=Obligation(
            type=obligation_type,
            description="Test obligation",
            expected_fhir_resource="Appointment",
            expected_specialty=expected_specialty,
            due_in_days=due_in_days,
            owner="care_coordinator",
        ),
        closure_conditions=closure_conditions,
        escalation=EscalationPlan(
            risk_level_if_overdue="high",
            route_to="Care Coordinator Agent",
            message="Test escalation message.",
        ),
    )


@pytest.fixture
def reader() -> FHIRBundleReader:
    return FHIRBundleReader()


@pytest.mark.unit
class TestOpenLoop:
    def test_open_bundle_within_window_is_open_pending(self, reader: FHIRBundleReader) -> None:
        contract = _build_contract()
        bundle = reader.load_bundle("open")
        result = check_loop_status(contract, bundle, now=_NOW_REFERENCE + timedelta(days=5))
        assert result.loop_status == "open_pending"
        assert result.days_open == 5
        assert result.risk_level in {"medium", "high"}
        assert any("Appointment" in m for m in result.missing_events)
        assert any("Communication" in m for m in result.missing_events)
        assert result.closure_evidence == []

    def test_open_bundle_overdue_is_open_risk_high(self, reader: FHIRBundleReader) -> None:
        contract = _build_contract()
        bundle = reader.load_bundle("open")
        result = check_loop_status(contract, bundle, now=_NOW_REFERENCE + timedelta(days=21))
        assert result.loop_status == "open_risk"
        assert result.days_open == 21
        assert result.risk_level == "high"
        assert any("overdue" in r.lower() for r in result.risk_reasons)
        assert any("Appointment" in m for m in result.missing_events)
        assert any("Communication" in m for m in result.missing_events)


@pytest.mark.unit
class TestClosedLoop:
    def test_closed_bundle_returns_closed_low_risk(self, reader: FHIRBundleReader) -> None:
        contract = _build_contract()
        bundle = reader.load_bundle("closed")
        result = check_loop_status(contract, bundle, now=_NOW_REFERENCE + timedelta(days=5))
        assert result.loop_status == "closed"
        assert result.risk_level == "low"
        assert result.missing_events == []
        appointment_refs = [e for e in result.closure_evidence if e.startswith("Appointment/")]
        communication_refs = [e for e in result.closure_evidence if e.startswith("Communication/")]
        assert appointment_refs == ["Appointment/pulm-appointment-001"]
        assert communication_refs == ["Communication/patient-message-001"]

    def test_closed_bundle_overdue_still_returns_closed(self, reader: FHIRBundleReader) -> None:
        contract = _build_contract()
        bundle = reader.load_bundle("closed")
        result = check_loop_status(contract, bundle, now=_NOW_REFERENCE + timedelta(days=99))
        assert result.loop_status == "closed"
        assert result.risk_level == "low"


@pytest.mark.unit
class TestPartiallyClosedLoop:
    def test_partial_within_window_is_open_pending(self, reader: FHIRBundleReader) -> None:
        contract = _build_contract()
        bundle = reader.load_bundle("partial")
        result = check_loop_status(contract, bundle, now=_NOW_REFERENCE + timedelta(days=5))
        assert result.loop_status == "open_pending"
        appointment_refs = [e for e in result.closure_evidence if e.startswith("Appointment/")]
        assert appointment_refs == ["Appointment/pulm-appointment-001"]
        assert any("Communication" in m for m in result.missing_events)
        assert not any("Appointment" in m for m in result.missing_events)

    def test_partial_overdue_is_open_risk(self, reader: FHIRBundleReader) -> None:
        contract = _build_contract()
        bundle = reader.load_bundle("partial")
        result = check_loop_status(contract, bundle, now=_NOW_REFERENCE + timedelta(days=21))
        assert result.loop_status == "open_risk"
        assert result.risk_level == "high"
        assert any("Communication" in m for m in result.missing_events)


@pytest.mark.unit
class TestSpecialtyMatching:
    def test_appointment_with_wrong_specialty_does_not_close(
        self, reader: FHIRBundleReader
    ) -> None:
        contract = _build_contract(expected_specialty="cardiology")
        contract = contract.model_copy(
            update={
                "closure_conditions": [
                    ClosureCondition(
                        resource="Appointment",
                        criteria="Appointment specialty equals cardiology and status is booked",
                    )
                ]
            }
        )
        bundle = reader.load_bundle("closed")
        result = check_loop_status(contract, bundle, now=_NOW_REFERENCE + timedelta(days=5))
        assert result.loop_status == "open_pending"
        appointment_refs = [e for e in result.closure_evidence if e.startswith("Appointment/")]
        assert appointment_refs == []

    def test_appointment_specialty_match_is_case_insensitive(
        self, reader: FHIRBundleReader
    ) -> None:
        contract = _build_contract().model_copy(
            update={
                "closure_conditions": [
                    ClosureCondition(
                        resource="Appointment",
                        criteria="Appointment specialty equals PULMONOLOGY and status is booked",
                    )
                ]
            }
        )
        bundle = reader.load_bundle("closed")
        result = check_loop_status(contract, bundle, now=_NOW_REFERENCE + timedelta(days=5))
        assert result.loop_status == "closed"


@pytest.mark.unit
class TestDateMath:
    def test_zero_due_days_is_overdue_immediately_when_unmet(
        self, reader: FHIRBundleReader
    ) -> None:
        contract = _build_contract(due_in_days=0)
        bundle = reader.load_bundle("open")
        result = check_loop_status(contract, bundle, now=_NOW_REFERENCE + timedelta(days=1))
        assert result.loop_status == "open_risk"
        assert result.days_open == 1

    def test_negative_clock_drift_clamps_to_zero(self, reader: FHIRBundleReader) -> None:
        contract = _build_contract()
        bundle = reader.load_bundle("open")
        result = check_loop_status(contract, bundle, now=_NOW_REFERENCE - timedelta(hours=3))
        assert result.days_open == 0


@pytest.mark.unit
class TestEmptyBundle:
    def test_empty_bundle_returns_open_with_no_evidence(self) -> None:
        contract = _build_contract()
        empty_bundle = {"resourceType": "Bundle", "type": "collection", "entry": []}
        result = check_loop_status(contract, empty_bundle, now=_NOW_REFERENCE + timedelta(days=5))
        assert result.closure_evidence == []
        assert result.loop_status == "open_pending"
        assert len(result.missing_events) == 2


@pytest.mark.unit
class TestCriticalLabValueTrigger:
    def test_critical_lab_overdue_is_high_risk(self, reader: FHIRBundleReader) -> None:
        contract = _build_contract(
            trigger_type="critical_lab_value",
            obligation_type="lab_review",
            expected_specialty=None,
            closure_conditions=[
                ClosureCondition(
                    resource="Observation",
                    criteria="Lab reviewed and finalized",
                )
            ],
        )
        bundle = reader.load_bundle("open")
        result = check_loop_status(contract, bundle, now=_NOW_REFERENCE + timedelta(days=21))
        assert result.loop_status == "open_risk"
        assert result.risk_level == "high"
        assert any("critical lab" in r.lower() for r in result.risk_reasons)


@pytest.mark.unit
class TestTaskOnlyClosure:
    def test_task_completed_closes_a_task_assignment_obligation(
        self, reader: FHIRBundleReader
    ) -> None:
        contract = _build_contract(
            obligation_type="task_assignment",
            closure_conditions=[
                ClosureCondition(
                    resource="Task",
                    criteria="Task assigned and active",
                )
            ],
        )
        bundle = reader.load_bundle("closed")
        result = check_loop_status(contract, bundle, now=_NOW_REFERENCE + timedelta(days=5))
        assert result.loop_status == "closed"
        task_refs = [e for e in result.closure_evidence if e.startswith("Task/")]
        assert task_refs == ["Task/follow-up-task-001"]


@pytest.mark.unit
class TestCriticalLabBundle:
    """Robert Chen / synthetic-patient-456 — critical hyperkalemia, Task-based closure."""

    def test_critical_lab_open_bundle_is_open_risk_when_overdue(
        self, reader: FHIRBundleReader
    ) -> None:
        contract = _build_contract(
            trigger_type="critical_lab_value",
            obligation_type="lab_review",
            expected_specialty=None,
            due_in_days=1,
            closure_conditions=[
                ClosureCondition(
                    resource="Task",
                    criteria="Critical lab review task assigned",
                ),
                ClosureCondition(
                    resource="Communication",
                    criteria="Patient notified about critical result",
                ),
            ],
        )
        bundle = reader.load_bundle("critical_lab_open")
        result = check_loop_status(contract, bundle, now=_NOW_REFERENCE + timedelta(days=2))
        assert result.loop_status == "open_risk"
        assert result.risk_level == "high"
        assert any("Task" in m for m in result.missing_events)
        assert any("Communication" in m for m in result.missing_events)

    def test_critical_lab_closed_bundle_returns_closed(self, reader: FHIRBundleReader) -> None:
        contract = _build_contract(
            trigger_type="critical_lab_value",
            obligation_type="lab_review",
            expected_specialty=None,
            due_in_days=1,
            closure_conditions=[
                ClosureCondition(
                    resource="Task",
                    criteria="Critical lab review task assigned",
                ),
                ClosureCondition(
                    resource="Communication",
                    criteria="Patient notified about critical result",
                ),
            ],
        )
        bundle = reader.load_bundle("critical_lab_closed")
        result = check_loop_status(contract, bundle, now=_NOW_REFERENCE + timedelta(hours=12))
        assert result.loop_status == "closed"
        assert result.risk_level == "low"
        assert any("Task/" in e for e in result.closure_evidence)
        assert any("Communication/" in e for e in result.closure_evidence)


@pytest.mark.unit
class TestPostpartumBundle:
    """Maria Garcia / synthetic-patient-987 — postpartum HTN, Communication+Appointment closure."""

    def test_postpartum_open_bundle_is_open_risk_when_overdue(
        self, reader: FHIRBundleReader
    ) -> None:
        contract = _build_contract(
            trigger_type="postpartum_follow_up",
            obligation_type="appointment_booking",
            expected_specialty="obstetrics",
            due_in_days=3,
            closure_conditions=[
                ClosureCondition(
                    resource="Appointment",
                    criteria="Appointment specialty equals obstetrics and status is booked",
                ),
                ClosureCondition(
                    resource="Communication",
                    criteria="Patient contacted about BP follow-up",
                ),
            ],
        )
        bundle = reader.load_bundle("postpartum_open")
        result = check_loop_status(contract, bundle, now=_NOW_REFERENCE + timedelta(days=5))
        assert result.loop_status == "open_risk"
        assert result.risk_level == "high"
        assert any("Appointment" in m for m in result.missing_events)
        assert any("Communication" in m for m in result.missing_events)

    def test_postpartum_closed_bundle_returns_closed(self, reader: FHIRBundleReader) -> None:
        contract = _build_contract(
            trigger_type="postpartum_follow_up",
            obligation_type="appointment_booking",
            expected_specialty="obstetrics",
            due_in_days=3,
            closure_conditions=[
                ClosureCondition(
                    resource="Appointment",
                    criteria="Appointment specialty equals obstetrics and status is booked",
                ),
                ClosureCondition(
                    resource="Communication",
                    criteria="Patient contacted about BP follow-up",
                ),
            ],
        )
        bundle = reader.load_bundle("postpartum_closed")
        result = check_loop_status(contract, bundle, now=_NOW_REFERENCE + timedelta(days=1))
        assert result.loop_status == "closed"
        assert result.risk_level == "low"
        appointment_refs = [e for e in result.closure_evidence if e.startswith("Appointment/")]
        assert appointment_refs == ["Appointment/postpartum-bp-check-987"]
