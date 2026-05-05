"""Tests for the MCP API-key auth middleware + FHIR header propagation."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from backend.config import settings
from backend.mcp.fhir_headers import get_current_fhir_context, parse_fhir_headers


@pytest.fixture
def with_loopguard_api_key(monkeypatch: pytest.MonkeyPatch) -> str:
    """Set a known API key for the duration of the test."""
    key = "test-loopguard-key-12345"
    monkeypatch.setattr(settings, "loopguard_api_key", key)
    return key


@pytest.mark.integration
class TestMcpAuthMiddleware:
    def test_mcp_request_without_api_key_returns_401(
        self, client: TestClient, with_loopguard_api_key: str
    ) -> None:
        resp = client.get("/mcp")
        assert resp.status_code == 401
        assert with_loopguard_api_key  # silence unused-arg lint
        assert "X-LoopGuard-API-Key" in resp.json()["detail"]

    def test_mcp_request_with_wrong_api_key_returns_401(
        self, client: TestClient, with_loopguard_api_key: str
    ) -> None:
        resp = client.get("/mcp", headers={"X-LoopGuard-API-Key": "wrong"})
        assert resp.status_code == 401
        assert with_loopguard_api_key  # silence unused-arg lint

    def test_mcp_request_with_correct_key_passes_auth(
        self, client: TestClient, with_loopguard_api_key: str
    ) -> None:
        # Once auth passes, the request reaches the MCP transport. We don't assert on the
        # specific status (MCP may reply 405/202/406 depending on the request shape) — only
        # that we got past the 401 gate.
        resp = client.get("/mcp", headers={"X-LoopGuard-API-Key": with_loopguard_api_key})
        assert resp.status_code != 401

    def test_health_endpoint_is_not_gated(
        self, client: TestClient, with_loopguard_api_key: str
    ) -> None:
        resp = client.get("/health")
        assert resp.status_code == 200
        assert with_loopguard_api_key  # silence unused-arg lint
        # confirm /health did not require the api key

    def test_rest_routes_not_gated(self, client: TestClient, with_loopguard_api_key: str) -> None:
        resp = client.get("/api/contracts")
        assert resp.status_code == 200
        assert with_loopguard_api_key  # silence unused-arg lint

    def test_no_api_key_configured_passes_through_with_warning(
        self,
        client: TestClient,
        monkeypatch: pytest.MonkeyPatch,
        caplog: pytest.LogCaptureFixture,
    ) -> None:
        from backend.mcp.auth import McpAuthMiddleware

        monkeypatch.setattr(settings, "loopguard_api_key", None)
        # Reset the once-per-process flag so the warning fires for this test
        monkeypatch.setattr(McpAuthMiddleware, "_unauth_warning_emitted", False)
        with caplog.at_level("WARNING", logger="loopguard.mcp.auth"):
            resp = client.get("/mcp")
        assert resp.status_code != 401
        assert any("LOOPGUARD_API_KEY is unset" in record.message for record in caplog.records)


@pytest.mark.unit
class TestFhirHeaderParsing:
    def test_all_headers_parsed(self) -> None:
        ctx = parse_fhir_headers(
            {
                "x-fhir-server-url": "https://fhir.example.com/r4",
                "x-fhir-access-token": "secret-token",
                "x-patient-id": "synthetic-patient-123",
                "x-fhir-refresh-token": "refresh-secret",
                "x-fhir-refresh-url": "https://auth.example.com/oauth/token",
            }
        )
        assert ctx.server_url == "https://fhir.example.com/r4"
        assert ctx.access_token == "secret-token"
        assert ctx.patient_id == "synthetic-patient-123"
        assert ctx.refresh_token == "refresh-secret"
        assert ctx.refresh_url == "https://auth.example.com/oauth/token"
        assert ctx.has_any_context() is True

    def test_no_headers_yields_empty_context(self) -> None:
        ctx = parse_fhir_headers({})
        assert ctx.has_any_context() is False
        assert ctx.access_token is None

    def test_safe_summary_does_not_leak_token_values(self) -> None:
        ctx = parse_fhir_headers(
            {
                "x-fhir-access-token": "ultra-secret-do-not-log",
                "x-fhir-refresh-token": "also-secret",
            }
        )
        summary = ctx.safe_summary()
        assert "ultra-secret-do-not-log" not in str(summary)
        assert "also-secret" not in str(summary)
        assert summary["access_token_present"] == "yes"
        assert summary["refresh_token_present"] == "yes"


@pytest.mark.integration
class TestFhirHeaderPropagation:
    def test_fhir_headers_are_parsed_and_logged_by_middleware(
        self,
        client: TestClient,
        with_loopguard_api_key: str,
        caplog: pytest.LogCaptureFixture,
    ) -> None:
        # ContextVars are per-async-task; reading the var from the test thread won't see what
        # the middleware set in the request handler's task. Instead, assert via the (safe)
        # log message — we already verified token redaction in TestFhirHeaderParsing, so we
        # know the log line is the right structural surface.
        with caplog.at_level("INFO", logger="loopguard.mcp.fhir"):
            client.get(
                "/mcp",
                headers={
                    "X-LoopGuard-API-Key": with_loopguard_api_key,
                    "X-FHIR-Server-URL": "https://fhir.example.com/r4",
                    "X-Patient-ID": "synthetic-patient-123",
                    "X-FHIR-Access-Token": "test-token",
                },
            )
        log_messages = [r.message for r in caplog.records]
        assert any(
            "FHIR context received" in m
            and "synthetic-patient-123" in m
            and "test-token" not in m  # token must never be logged
            for m in log_messages
        )

    def test_parse_helper_used_directly(self) -> None:
        """Smoke check that parse_fhir_headers is the same surface the middleware uses."""
        ctx = parse_fhir_headers(
            {
                "x-fhir-server-url": "https://fhir.example.com/r4",
                "x-fhir-access-token": "test",
                "x-patient-id": "synthetic-patient-123",
            }
        )
        assert ctx.patient_id == "synthetic-patient-123"
        # Also verify the ContextVar is wired (not just smoke-imported)
        assert get_current_fhir_context() is not None
