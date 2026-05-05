"""pytest fixtures for the LoopGuard backend test suite."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import UTC, datetime
from typing import Any

import pytest
from fastapi.testclient import TestClient

from backend.app import app
from backend.contracts.llm_client import MockLLMClient, get_llm_client
from backend.contracts.schema import (
    ClinicalTrigger,
    ClosureCondition,
    EscalationPlan,
    HandoffContract,
    Obligation,
)
from backend.contracts.store import contract_store
from backend.fhir.client import FHIRBundleReader
from backend.tests.fixtures.extractor_transcripts import DEFAULT_TRANSCRIPTS


@pytest.fixture
def mock_llm() -> MockLLMClient:
    """Default mock LLM client preloaded with the canonical extractor transcripts."""
    return MockLLMClient(responses=dict(DEFAULT_TRANSCRIPTS))


@pytest.fixture
def client(mock_llm: MockLLMClient) -> Iterator[TestClient]:
    """Synchronous FastAPI test client with the LLM dependency overridden to a mock.

    Enters the TestClient as a context manager so FastAPI's lifespan runs — the MCP
    Streamable-HTTP session manager initializes its anyio task group during startup, and
    requests to ``/mcp`` will 500 with "Task group is not initialized" without it.

    The FastMCP session manager is single-shot — calling ``.run()`` twice on the same
    instance raises. We reset ``_session_manager`` to ``None`` before each test so the next
    lifespan startup creates a fresh manager. Resets the contract store between tests so
    smoke tests don't leak state.
    """
    contract_store.clear()
    # The MCP session manager is single-shot — flip its `_has_started` flag back to False
    # so each test's lifespan startup can re-enter `run()` without raising. The flag is
    # private SDK state but exists explicitly as a re-run guard, not for connection-state.
    from backend.mcp.server import loopguard_mcp_server

    if loopguard_mcp_server._session_manager is not None:
        loopguard_mcp_server._session_manager._has_started = False
        loopguard_mcp_server._session_manager._task_group = None
    app.dependency_overrides[get_llm_client] = lambda: mock_llm
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.pop(get_llm_client, None)


@pytest.fixture
def bundle_reader() -> FHIRBundleReader:
    return FHIRBundleReader()


@pytest.fixture
def open_loop_bundle(bundle_reader: FHIRBundleReader) -> dict[str, Any]:
    return bundle_reader.load_bundle("open")


@pytest.fixture
def closed_loop_bundle(bundle_reader: FHIRBundleReader) -> dict[str, Any]:
    return bundle_reader.load_bundle("closed")


@pytest.fixture
def sample_open_contract() -> HandoffContract:
    """The canonical 'lung nodule, no follow-up' contract used across tests and the demo."""
    return HandoffContract(
        contract_id="loop-contract-001",
        patient_id="synthetic-patient-123",
        created_by_agent="Radiology Follow-Up Agent",
        created_at=datetime(2026, 4, 13, 10, 15, tzinfo=UTC),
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
            ClosureCondition(
                resource="Communication",
                criteria="Patient contacted about follow-up plan",
            ),
        ],
        escalation=EscalationPlan(
            risk_level_if_overdue="high",
            route_to="Care Coordinator Agent",
            message="Pulmonology follow-up has not been scheduled within expected window.",
        ),
    )


@pytest.fixture
def sample_closed_contract(sample_open_contract: HandoffContract) -> HandoffContract:
    """Same shape, different contract_id, used for closed-loop scenarios."""
    return sample_open_contract.model_copy(update={"contract_id": "loop-contract-002"})
