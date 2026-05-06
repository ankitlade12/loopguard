"""Live FHIR client — fetches Bundles from a real SMART-on-FHIR server.

When Prompt Opinion injects ``X-FHIR-Server-URL`` + ``X-FHIR-Access-Token`` headers via
SHARP-on-MCP, this client issues an outbound ``GET`` against the FHIR server to retrieve a
``Patient/{id}/$everything`` Bundle. The returned dict is shape-compatible with the synthetic
bundles in ``backend/fhir/synthetic_bundles/`` so the deterministic closure checker doesn't
care whether the data is live or fixture.

If no FHIR context is available, callers fall back to the synthetic bundle reader. This
preserves the demo path while making LoopGuard ready for real-data deployments.
"""

from __future__ import annotations

import logging
from typing import Any

import httpx

logger = logging.getLogger("loopguard.fhir.live")


class LiveFhirError(RuntimeError):
    """Raised when the live FHIR server returns an unusable response."""


class LiveFHIRClient:
    """Async httpx client for SMART-on-FHIR ``$everything`` reads.

    Constructor takes an optional ``transport`` so tests can inject ``httpx.MockTransport``
    without monkey-patching. In production, transport is None and httpx uses its default.
    """

    DEFAULT_TIMEOUT_SECONDS = 10.0

    def __init__(
        self,
        *,
        timeout_seconds: float | None = None,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._timeout = timeout_seconds or self.DEFAULT_TIMEOUT_SECONDS
        self._transport = transport

    async def fetch_patient_everything(
        self,
        *,
        server_url: str,
        access_token: str,
        patient_id: str,
    ) -> dict[str, Any]:
        """Issue ``GET {server_url}/Patient/{patient_id}/$everything`` and return the Bundle.

        Raises ``LiveFhirError`` if the response is not a 2xx FHIR Bundle. Never logs the
        access token. Network and decode errors propagate as ``LiveFhirError`` with the
        underlying cause attached so the MCP tool handler can surface a structured error
        without leaking secrets.
        """
        base = server_url.rstrip("/")
        url = f"{base}/Patient/{patient_id}/$everything"
        headers = {
            "Authorization": f"Bearer {access_token}",
            "Accept": "application/fhir+json",
        }
        logger.info("Live FHIR fetch — server=%s patient=%s", base, patient_id)

        client_kwargs: dict[str, Any] = {"timeout": self._timeout}
        if self._transport is not None:
            client_kwargs["transport"] = self._transport

        try:
            async with httpx.AsyncClient(**client_kwargs) as client:
                response = await client.get(url, headers=headers)
        except httpx.HTTPError as exc:
            raise LiveFhirError(f"FHIR network error: {exc}") from exc

        if response.status_code >= 400:
            raise LiveFhirError(
                f"FHIR server returned {response.status_code} for Patient/{patient_id}/$everything"
            )

        try:
            data = response.json()
        except ValueError as exc:
            raise LiveFhirError(f"FHIR response was not JSON: {exc}") from exc

        if not isinstance(data, dict) or data.get("resourceType") != "Bundle":
            raise LiveFhirError(
                f"FHIR server did not return a Bundle (got {data.get('resourceType') if isinstance(data, dict) else type(data).__name__})"
            )
        return data


live_fhir_client = LiveFHIRClient()
"""Module-level singleton used by the bundle resolver. Tests construct their own with a transport."""
