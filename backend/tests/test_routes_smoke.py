"""End-to-end smoke tests over the FastAPI routes.

Phase 2 wires the LLM-backed extractor into POST /api/contracts. The conftest fixture
overrides `get_llm_client` with a `MockLLMClient` so these tests stay hermetic. The
end-to-end thin slice from Phase 1 — create → check (open) → escalate → check (closed) —
must still round-trip with the real deterministic checker.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

_LUNG_NODULE_RECOMMENDATION = (
    "Suspicious pulmonary nodule on CT chest. Pulmonology follow-up recommended within 14 days."
)
_DISCHARGE_RECOMMENDATION = (
    "Patient discharged today. Cardiology follow-up appointment within 7 days."
)


def _create_canonical_contract(client: TestClient) -> str:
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
class TestHealth:
    def test_health_returns_ok(self, client: TestClient) -> None:
        resp = client.get("/health")
        assert resp.status_code == 200
        body = resp.json()
        assert body["status"] == "ok"
        assert body["version"]


@pytest.mark.integration
class TestContractsRoutes:
    def test_create_canonical_contract(self, client: TestClient) -> None:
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
        assert body["contract_id"].startswith("loop-contract-")
        assert body["obligation"]["expected_specialty"] == "pulmonology"
        assert body["obligation"]["due_in_days"] == 14
        assert body["escalation"]["risk_level_if_overdue"] == "high"

    def test_create_discharge_contract_returns_cardiology(self, client: TestClient) -> None:
        resp = client.post(
            "/api/contracts",
            json={
                "patient_id": "synthetic-patient-456",
                "source_agent": "Discharge Agent",
                "recommendation": _DISCHARGE_RECOMMENDATION,
            },
        )
        assert resp.status_code == 201
        body = resp.json()
        assert body["contract_id"].startswith("loop-contract-")
        assert body["obligation"]["expected_specialty"] == "cardiology"
        assert body["obligation"]["due_in_days"] == 7
        assert body["escalation"]["risk_level_if_overdue"] == "medium"

    def test_get_contract_round_trip(self, client: TestClient) -> None:
        contract_id = _create_canonical_contract(client)
        resp = client.get(f"/api/contracts/{contract_id}")
        assert resp.status_code == 200
        assert resp.json()["contract_id"] == contract_id

    def test_get_unknown_contract_404(self, client: TestClient) -> None:
        resp = client.get("/api/contracts/does-not-exist")
        assert resp.status_code == 404


@pytest.mark.integration
class TestStatusRoute:
    def test_open_loop_returns_open_risk(self, client: TestClient) -> None:
        contract_id = _create_canonical_contract(client)
        resp = client.get(
            f"/api/contracts/{contract_id}/status?bundle=open&as_of_days_after_creation=21"
        )
        assert resp.status_code == 200
        body = resp.json()
        assert body["loop_status"] == "open_risk"
        assert body["risk_level"] == "high"
        assert any("Appointment" in m for m in body["missing_events"])

    def test_closed_loop_returns_closed(self, client: TestClient) -> None:
        contract_id = _create_canonical_contract(client)
        resp = client.get(f"/api/contracts/{contract_id}/status?bundle=closed")
        assert resp.status_code == 200
        body = resp.json()
        assert body["loop_status"] == "closed"
        assert body["risk_level"] == "low"
        assert any("Appointment" in evidence for evidence in body["closure_evidence"])


@pytest.mark.integration
class TestEscalateRoute:
    def test_escalate_canonical_contract(self, client: TestClient) -> None:
        contract_id = _create_canonical_contract(client)
        resp = client.post(
            f"/api/contracts/{contract_id}/escalate",
            json={"risk_level": "high", "route_to": "Care Coordinator Agent"},
        )
        assert resp.status_code == 200
        body = resp.json()
        assert body["escalation_status"] == "sent"
        assert body["assigned_to"] == "Care Coordinator Agent"
        assert contract_id in body["message"]

    def test_escalate_unknown_contract_404(self, client: TestClient) -> None:
        resp = client.post(
            "/api/contracts/no-such-contract/escalate",
            json={"risk_level": "high", "route_to": "Care Coordinator Agent"},
        )
        assert resp.status_code == 404


@pytest.mark.integration
class TestEndToEndDemoFlow:
    """The thin end-to-end slice: red → escalate → green, end-to-end through the real extractor."""

    def test_red_to_green_round_trip(self, client: TestClient) -> None:
        # 1. Create the contract from the canonical recommendation (mocked LLM)
        contract_id = _create_canonical_contract(client)

        # 2. Check status against the open-loop bundle 21 days after creation → open_risk
        open_resp = client.get(
            f"/api/contracts/{contract_id}/status?bundle=open&as_of_days_after_creation=21"
        )
        assert open_resp.status_code == 200
        assert open_resp.json()["loop_status"] == "open_risk"

        # 3. Escalate
        escalate_resp = client.post(
            f"/api/contracts/{contract_id}/escalate",
            json={"risk_level": "high", "route_to": "Care Coordinator Agent"},
        )
        assert escalate_resp.status_code == 200
        assert escalate_resp.json()["escalation_status"] == "sent"

        # 4. Re-check against the closed-loop bundle → closed
        closed_resp = client.get(f"/api/contracts/{contract_id}/status?bundle=closed")
        assert closed_resp.status_code == 200
        assert closed_resp.json()["loop_status"] == "closed"
