"""Tests for the live FHIR client + resolve_bundle dispatcher.

We use ``httpx.MockTransport`` (built into httpx) so no real network calls happen and we
don't need to add a respx/pytest-httpx dependency. The MockTransport receives the actual
``httpx.Request`` so we can assert on URL, headers, and the Authorization bearer.
"""

from __future__ import annotations

import json
from typing import Any

import httpx
import pytest

from backend.fhir.client import resolve_bundle
from backend.fhir.live_client import LiveFHIRClient, LiveFhirError
from backend.mcp.fhir_headers import FhirContext

_FAKE_BUNDLE: dict[str, Any] = {
    "resourceType": "Bundle",
    "type": "searchset",
    "entry": [
        {
            "resource": {
                "resourceType": "Patient",
                "id": "live-pt-1",
                "meta": {
                    "tag": [
                        {
                            "system": "http://terminology.hl7.org/CodeSystem/v3-ActReason",
                            "code": "HTEST",
                            "display": "test health data",
                        }
                    ]
                },
            }
        }
    ],
}


def _ok_handler(captured: dict[str, Any]) -> Any:
    """Return a 200 Bundle and stash the request for assertions."""

    def handler(request: httpx.Request) -> httpx.Response:
        captured["url"] = str(request.url)
        captured["authorization"] = request.headers.get("authorization")
        captured["accept"] = request.headers.get("accept")
        return httpx.Response(200, json=_FAKE_BUNDLE)

    return handler


@pytest.mark.unit
class TestLiveFHIRClient:
    async def test_fetch_returns_bundle_and_uses_bearer_auth(self) -> None:
        captured: dict[str, Any] = {}
        client = LiveFHIRClient(transport=httpx.MockTransport(_ok_handler(captured)))

        bundle = await client.fetch_patient_everything(
            server_url="https://fhir.example.test/r4",
            access_token="token-abc",
            patient_id="live-pt-1",
        )

        assert bundle == _FAKE_BUNDLE
        assert captured["url"] == "https://fhir.example.test/r4/Patient/live-pt-1/$everything"
        assert captured["authorization"] == "Bearer token-abc"
        assert captured["accept"] == "application/fhir+json"

    async def test_strips_trailing_slash_on_server_url(self) -> None:
        captured: dict[str, Any] = {}
        client = LiveFHIRClient(transport=httpx.MockTransport(_ok_handler(captured)))
        await client.fetch_patient_everything(
            server_url="https://fhir.example.test/r4/",
            access_token="t",
            patient_id="p1",
        )
        assert captured["url"] == "https://fhir.example.test/r4/Patient/p1/$everything"

    async def test_4xx_response_raises_typed_error(self) -> None:
        def handler(_: httpx.Request) -> httpx.Response:
            return httpx.Response(401, json={"error": "unauthorized"})

        client = LiveFHIRClient(transport=httpx.MockTransport(handler))
        with pytest.raises(LiveFhirError, match="401"):
            await client.fetch_patient_everything(
                server_url="https://fhir.example.test",
                access_token="bad",
                patient_id="p1",
            )

    async def test_non_bundle_response_raises_typed_error(self) -> None:
        def handler(_: httpx.Request) -> httpx.Response:
            return httpx.Response(200, json={"resourceType": "OperationOutcome"})

        client = LiveFHIRClient(transport=httpx.MockTransport(handler))
        with pytest.raises(LiveFhirError, match="not return a Bundle"):
            await client.fetch_patient_everything(
                server_url="https://fhir.example.test",
                access_token="t",
                patient_id="p1",
            )

    async def test_invalid_json_raises_typed_error(self) -> None:
        def handler(_: httpx.Request) -> httpx.Response:
            return httpx.Response(
                200, content=b"not json", headers={"content-type": "application/fhir+json"}
            )

        client = LiveFHIRClient(transport=httpx.MockTransport(handler))
        with pytest.raises(LiveFhirError, match="not JSON"):
            await client.fetch_patient_everything(
                server_url="https://fhir.example.test",
                access_token="t",
                patient_id="p1",
            )

    async def test_network_error_raises_typed_error(self) -> None:
        def handler(_: httpx.Request) -> httpx.Response:
            raise httpx.ConnectError("boom")

        client = LiveFHIRClient(transport=httpx.MockTransport(handler))
        with pytest.raises(LiveFhirError, match="network error"):
            await client.fetch_patient_everything(
                server_url="https://fhir.example.test",
                access_token="t",
                patient_id="p1",
            )


@pytest.mark.unit
class TestResolveBundleDispatch:
    async def test_falls_back_to_synthetic_when_no_fhir_context(self) -> None:
        bundle = await resolve_bundle("open", fhir_ctx=FhirContext())
        # Synthetic bundle marker: HTEST tag on at least one resource
        tags = [
            tag.get("code")
            for entry in bundle.get("entry", [])
            for tag in entry.get("resource", {}).get("meta", {}).get("tag", [])
        ]
        assert "HTEST" in tags

    async def test_falls_back_to_synthetic_when_partial_context(self) -> None:
        # Has server URL but no token → still synthetic
        ctx = FhirContext(server_url="https://fhir.example", patient_id="p1")
        bundle = await resolve_bundle("open", fhir_ctx=ctx)
        assert bundle["resourceType"] == "Bundle"

    async def test_uses_live_client_when_full_context_present(self) -> None:
        captured: dict[str, Any] = {}
        live = LiveFHIRClient(transport=httpx.MockTransport(_ok_handler(captured)))
        ctx = FhirContext(
            server_url="https://fhir.example.test/r4",
            access_token="live-token",
            patient_id="live-pt-1",
        )

        bundle = await resolve_bundle("open", fhir_ctx=ctx, live_client=live)

        assert bundle == _FAKE_BUNDLE
        assert "live-pt-1" in captured["url"]
        assert captured["authorization"] == "Bearer live-token"

    async def test_live_path_propagates_typed_error(self) -> None:
        def handler(_: httpx.Request) -> httpx.Response:
            return httpx.Response(500, json={"error": "boom"})

        live = LiveFHIRClient(transport=httpx.MockTransport(handler))
        ctx = FhirContext(
            server_url="https://fhir.example.test",
            access_token="t",
            patient_id="p1",
        )
        with pytest.raises(LiveFhirError):
            await resolve_bundle("open", fhir_ctx=ctx, live_client=live)


@pytest.mark.unit
class TestLiveFhirErrorDoesNotLeakToken:
    async def test_error_message_does_not_contain_token(self) -> None:
        def handler(_: httpx.Request) -> httpx.Response:
            return httpx.Response(401, json={"error": "unauthorized"})

        client = LiveFHIRClient(transport=httpx.MockTransport(handler))
        try:
            await client.fetch_patient_everything(
                server_url="https://fhir.example.test",
                access_token="super-secret-token-xyz",
                patient_id="p1",
            )
        except LiveFhirError as exc:
            assert "super-secret-token-xyz" not in str(exc)
            assert "super-secret-token-xyz" not in json.dumps(exc.args)
        else:
            pytest.fail("Expected LiveFhirError")
