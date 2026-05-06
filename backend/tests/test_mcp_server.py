"""Direct tests of the FastMCP tool callables.

The MCP transport (Streamable HTTP, session manager, JSON-RPC framing) is exercised by the
FastMCP test harness and ``test_mcp_auth.py``. This file targets the *tool implementations* —
the business logic LoopGuard exposes — by invoking them via ``server.call_tool()``, which
runs the same code path Prompt Opinion's runtime would hit at the other end of the wire.
"""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any, cast

import pytest

from backend.contracts.llm_client import MockLLMClient
from backend.contracts.store import contract_store
from backend.mcp.server import _LlmClientHolder, loopguard_mcp_server
from backend.tests.fixtures.extractor_transcripts import DEFAULT_TRANSCRIPTS


async def _call(name: str, payload: dict[str, Any]) -> dict[str, Any]:
    """Invoke a tool and return its structured-content dict.

    FastMCP's ``call_tool`` is typed ``Sequence[ContentBlock] | dict[str, Any]`` but at runtime
    returns ``tuple[Sequence[ContentBlock], dict[str, Any]]`` for tools that produce structured
    output. We cast through ``Any`` so mypy doesn't fight the tuple destructuring.
    """
    raw = await loopguard_mcp_server.call_tool(name, {"payload": payload})
    _, structured = cast("tuple[Any, dict[str, Any]]", raw)
    return structured


_LUNG_NODULE_RECOMMENDATION = (
    "Suspicious pulmonary nodule on CT chest. Pulmonology follow-up recommended within 14 days."
)
_DISCHARGE_RECOMMENDATION = (
    "Patient discharged today. Cardiology follow-up appointment within 7 days."
)


@pytest.fixture(autouse=True)
def _reset_state() -> Iterator[None]:
    contract_store.clear()
    _LlmClientHolder.client = MockLLMClient(responses=dict(DEFAULT_TRANSCRIPTS))
    yield
    _LlmClientHolder.client = None


@pytest.mark.integration
class TestCreateHandoffContractTool:
    async def test_lung_nodule_creates_pulmonology_contract(self) -> None:
        contract = await _call(
            "create_handoff_contract",
            {
                "recommendation": _LUNG_NODULE_RECOMMENDATION,
                "patient_id": "synthetic-patient-123",
                "source_agent": "Radiology Follow-Up Agent",
                "evidence_refs": ["DiagnosticReport/ct-chest-001"],
            },
        )
        assert contract["obligation"]["expected_specialty"] == "pulmonology"
        assert contract["obligation"]["due_in_days"] == 14
        assert contract["escalation"]["risk_level_if_overdue"] == "high"
        # Stored for later tools to look up
        assert contract_store.get(contract["contract_id"]) is not None

    async def test_discharge_creates_cardiology_contract(self) -> None:
        contract = await _call(
            "create_handoff_contract",
            {
                "recommendation": _DISCHARGE_RECOMMENDATION,
                "patient_id": "synthetic-patient-456",
                "source_agent": "Discharge Agent",
                "evidence_refs": [],
            },
        )
        assert contract["obligation"]["expected_specialty"] == "cardiology"
        assert contract["obligation"]["due_in_days"] == 7


@pytest.mark.integration
class TestCheckLoopStatusTool:
    async def test_open_bundle_within_window_is_open_pending(self) -> None:
        contract = await _call(
            "create_handoff_contract",
            {
                "recommendation": _LUNG_NODULE_RECOMMENDATION,
                "patient_id": "synthetic-patient-123",
                "source_agent": "Radiology Follow-Up Agent",
            },
        )
        status = await _call(
            "check_loop_status",
            {
                "contract_id": contract["contract_id"],
                "bundle": "open",
                "as_of_days_after_creation": 5,
            },
        )
        assert status["loop_status"] == "open_pending"

    async def test_open_bundle_overdue_is_open_risk(self) -> None:
        contract = await _call(
            "create_handoff_contract",
            {
                "recommendation": _LUNG_NODULE_RECOMMENDATION,
                "patient_id": "synthetic-patient-123",
                "source_agent": "Radiology Follow-Up Agent",
            },
        )
        status = await _call(
            "check_loop_status",
            {
                "contract_id": contract["contract_id"],
                "bundle": "open",
                "as_of_days_after_creation": 21,
            },
        )
        assert status["loop_status"] == "open_risk"
        assert status["risk_level"] == "high"

    async def test_closed_bundle_returns_closed(self) -> None:
        contract = await _call(
            "create_handoff_contract",
            {
                "recommendation": _LUNG_NODULE_RECOMMENDATION,
                "patient_id": "synthetic-patient-123",
                "source_agent": "Radiology Follow-Up Agent",
            },
        )
        status = await _call(
            "check_loop_status",
            {"contract_id": contract["contract_id"], "bundle": "closed"},
        )
        assert status["loop_status"] == "closed"
        assert status["risk_level"] == "low"


@pytest.mark.integration
class TestFindMissingClosureTool:
    async def test_returns_only_missing_events_view(self) -> None:
        contract = await _call(
            "create_handoff_contract",
            {
                "recommendation": _LUNG_NODULE_RECOMMENDATION,
                "patient_id": "synthetic-patient-123",
                "source_agent": "Radiology Follow-Up Agent",
            },
        )
        missing = await _call(
            "find_missing_closure_events",
            {
                "contract_id": contract["contract_id"],
                "bundle": "open",
                "as_of_days_after_creation": 21,
            },
        )
        assert missing["loop_status"] == "open_risk"
        assert missing["risk_level"] == "high"
        assert any("Appointment" in m for m in missing["missing_events"])
        # The thin-slice view does not include closure_evidence or risk_reasons
        assert "closure_evidence" not in missing
        assert "risk_reasons" not in missing


@pytest.mark.integration
class TestEscalateOpenLoopTool:
    async def test_escalate_marks_contract(self) -> None:
        contract = await _call(
            "create_handoff_contract",
            {
                "recommendation": _LUNG_NODULE_RECOMMENDATION,
                "patient_id": "synthetic-patient-123",
                "source_agent": "Radiology Follow-Up Agent",
            },
        )
        contract_id = contract["contract_id"]
        assert contract_store.is_escalated(contract_id) is False

        escalation = await _call(
            "escalate_open_loop",
            {
                "contract_id": contract_id,
                "risk_level": "high",
                "route_to": "Care Coordinator Agent",
            },
        )
        assert escalation["escalation_status"] == "sent"
        assert escalation["assigned_to"] == "Care Coordinator Agent"
        assert contract_store.is_escalated(contract_id) is True


@pytest.mark.integration
class TestGenerateAuditReceiptTool:
    async def test_full_red_to_green_lifecycle_through_mcp_tools(self) -> None:
        # 1. Create
        contract = await _call(
            "create_handoff_contract",
            {
                "recommendation": _LUNG_NODULE_RECOMMENDATION,
                "patient_id": "synthetic-patient-123",
                "source_agent": "Radiology Follow-Up Agent",
                "evidence_refs": ["DiagnosticReport/ct-chest-001"],
            },
        )
        contract_id = contract["contract_id"]

        # 2. First receipt: open_pending, not escalated, no actual closure
        receipt = await _call("generate_loop_audit_receipt", {"contract_id": contract_id})
        assert receipt["status"] == "open_pending"
        assert receipt["escalated"] is False
        assert receipt["actual_closure"] is None

        # 3. Run check at 21 days (open_risk)
        await _call(
            "check_loop_status",
            {
                "contract_id": contract_id,
                "bundle": "open",
                "as_of_days_after_creation": 21,
            },
        )

        # 4. Escalate
        await _call(
            "escalate_open_loop",
            {
                "contract_id": contract_id,
                "risk_level": "high",
                "route_to": "Care Coordinator Agent",
            },
        )

        # 5. Receipt now reflects open_risk + escalated
        receipt = await _call("generate_loop_audit_receipt", {"contract_id": contract_id})
        assert receipt["status"] == "open_risk"
        assert receipt["escalated"] is True

        # 6. Re-check against closed bundle
        await _call(
            "check_loop_status",
            {"contract_id": contract_id, "bundle": "closed"},
        )

        # 7. Final receipt: closed, with actual FHIR evidence
        receipt = await _call("generate_loop_audit_receipt", {"contract_id": contract_id})
        assert receipt["status"] == "closed"
        assert receipt["escalated"] is True
        assert receipt["actual_closure"] is not None
        assert cast("str", receipt["actual_closure"]).startswith("Appointment/")


@pytest.mark.integration
class TestUnknownContract:
    async def test_check_unknown_contract_raises(self) -> None:
        from mcp.server.fastmcp.exceptions import ToolError

        with pytest.raises(ToolError):
            await _call(
                "check_loop_status",
                {"contract_id": "does-not-exist", "bundle": "open"},
            )

    async def test_escalate_unknown_contract_raises(self) -> None:
        from mcp.server.fastmcp.exceptions import ToolError

        with pytest.raises(ToolError):
            await _call(
                "escalate_open_loop",
                {
                    "contract_id": "does-not-exist",
                    "risk_level": "high",
                    "route_to": "x",
                },
            )

    async def test_audit_receipt_unknown_contract_raises(self) -> None:
        from mcp.server.fastmcp.exceptions import ToolError

        with pytest.raises(ToolError):
            await _call(
                "generate_loop_audit_receipt",
                {"contract_id": "does-not-exist"},
            )


@pytest.mark.integration
class TestListOpenLoopsForPatientTool:
    async def test_returns_only_open_contracts_for_target_patient(self) -> None:
        # Patient 123 — one open, one closed
        open_contract = await _call(
            "create_handoff_contract",
            {
                "recommendation": _LUNG_NODULE_RECOMMENDATION,
                "patient_id": "synthetic-patient-123",
                "source_agent": "Radiology Follow-Up Agent",
            },
        )
        closed_contract = await _call(
            "create_handoff_contract",
            {
                "recommendation": _LUNG_NODULE_RECOMMENDATION,
                "patient_id": "synthetic-patient-123",
                "source_agent": "Radiology Follow-Up Agent",
            },
        )
        # Different patient — should not appear in patient-123 query
        await _call(
            "create_handoff_contract",
            {
                "recommendation": _DISCHARGE_RECOMMENDATION,
                "patient_id": "synthetic-patient-456",
                "source_agent": "Discharge Agent",
            },
        )

        # Mark the second contract as closed
        await _call(
            "check_loop_status",
            {"contract_id": closed_contract["contract_id"], "bundle": "closed"},
        )

        raw = await loopguard_mcp_server.call_tool(
            "list_open_loops_for_patient",
            {"payload": {"patient_id": "synthetic-patient-123"}},
        )
        _, structured = cast("tuple[Any, dict[str, Any]]", raw)
        # FastMCP wraps list returns in a {"result": [...]} envelope
        result_list = cast("list[dict[str, Any]]", structured["result"])

        ids = {c["contract_id"] for c in result_list}
        assert open_contract["contract_id"] in ids
        assert closed_contract["contract_id"] not in ids
        # No leakage from other patient
        assert all(c["patient_id"] == "synthetic-patient-123" for c in result_list)

    async def test_unknown_patient_returns_empty_list(self) -> None:
        raw = await loopguard_mcp_server.call_tool(
            "list_open_loops_for_patient",
            {"payload": {"patient_id": "no-such-patient"}},
        )
        _, structured = cast("tuple[Any, dict[str, Any]]", raw)
        result_list = cast("list[dict[str, Any]]", structured["result"])
        assert result_list == []


@pytest.mark.integration
class TestGetContractHistoryTool:
    async def test_history_records_create_check_and_escalate(self) -> None:
        contract = await _call(
            "create_handoff_contract",
            {
                "recommendation": _LUNG_NODULE_RECOMMENDATION,
                "patient_id": "synthetic-patient-123",
                "source_agent": "Radiology Follow-Up Agent",
            },
        )
        contract_id = contract["contract_id"]

        await _call(
            "check_loop_status",
            {
                "contract_id": contract_id,
                "bundle": "open",
                "as_of_days_after_creation": 21,
            },
        )
        await _call(
            "escalate_open_loop",
            {
                "contract_id": contract_id,
                "risk_level": "high",
                "route_to": "Care Coordinator Agent",
            },
        )
        await _call(
            "check_loop_status",
            {"contract_id": contract_id, "bundle": "closed"},
        )

        history = await _call("get_contract_history", {"contract_id": contract_id})
        assert history["contract_id"] == contract_id
        events = history["events"]
        assert [e["event_type"] for e in events] == [
            "created",
            "status_checked",
            "escalated",
            "status_checked",
        ]
        # Loop status should be tracked on each status_checked event
        status_events = [e for e in events if e["event_type"] == "status_checked"]
        assert status_events[0]["loop_status"] == "open_risk"
        assert status_events[1]["loop_status"] == "closed"

    async def test_unknown_contract_raises(self) -> None:
        from mcp.server.fastmcp.exceptions import ToolError

        with pytest.raises(ToolError):
            await _call("get_contract_history", {"contract_id": "does-not-exist"})


@pytest.mark.unit
class TestServerHasAllLoopGuardTools:
    async def test_tools_list_contains_all_seven(self) -> None:
        tools = await loopguard_mcp_server.list_tools()
        names = {t.name for t in tools}
        assert names == {
            "create_handoff_contract",
            "check_loop_status",
            "find_missing_closure_events",
            "escalate_open_loop",
            "generate_loop_audit_receipt",
            "list_open_loops_for_patient",
            "get_contract_history",
        }
