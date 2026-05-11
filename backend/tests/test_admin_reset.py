"""Tests for /admin/reset — the demo-state wipe endpoint."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from backend.config import settings
from backend.contracts.store import contract_store

_LUNG_NODULE_RECOMMENDATION = (
    "Suspicious pulmonary nodule on CT chest. Pulmonology follow-up recommended within 14 days."
)


@pytest.fixture
def with_loopguard_api_key(monkeypatch: pytest.MonkeyPatch) -> str:
    """Set a known API key for the duration of the test."""
    key = "test-reset-key-abc-123"
    monkeypatch.setattr(settings, "loopguard_api_key", key)
    return key


@pytest.mark.integration
class TestAdminReset:
    def test_reset_without_api_key_returns_401(
        self, client: TestClient, with_loopguard_api_key: str
    ) -> None:
        resp = client.post("/admin/reset")
        assert resp.status_code == 401
        assert "X-LoopGuard-API-Key" in resp.json()["detail"]
        assert with_loopguard_api_key  # silence unused-arg lint

    def test_reset_with_wrong_api_key_returns_401(
        self, client: TestClient, with_loopguard_api_key: str
    ) -> None:
        resp = client.post("/admin/reset", headers={"X-LoopGuard-API-Key": "wrong"})
        assert resp.status_code == 401
        assert with_loopguard_api_key  # silence unused-arg lint

    def test_reset_with_correct_key_clears_store(
        self, client: TestClient, with_loopguard_api_key: str
    ) -> None:
        # Seed a real contract via the existing creation route.
        create_resp = client.post(
            "/api/contracts",
            json={
                "patient_id": "synthetic-patient-123",
                "source_agent": "Radiology Follow-Up Agent",
                "recommendation": _LUNG_NODULE_RECOMMENDATION,
                "evidence_refs": ["DiagnosticReport/ct-chest-001"],
            },
        )
        assert create_resp.status_code == 201
        assert len(contract_store.list_all()) >= 1

        reset_resp = client.post(
            "/admin/reset", headers={"X-LoopGuard-API-Key": with_loopguard_api_key}
        )
        assert reset_resp.status_code == 200
        assert reset_resp.json() == {"status": "ok", "cleared": True}
        assert contract_store.list_all() == []

    def test_reset_refuses_when_no_key_configured(
        self, client: TestClient, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(settings, "loopguard_api_key", None)
        resp = client.post("/admin/reset", headers={"X-LoopGuard-API-Key": "anything"})
        assert resp.status_code == 503
        assert "not configured" in resp.json()["detail"]
