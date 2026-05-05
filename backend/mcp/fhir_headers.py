"""Parse and propagate the SHARP-on-MCP FHIR context headers.

Prompt Opinion injects these HTTP headers on every MCP tool call:

- ``X-FHIR-Server-URL`` — base URL of the FHIR server the tool may read from
- ``X-FHIR-Access-Token`` — bearer for that FHIR server (write-only — never log the value)
- ``X-Patient-ID`` — current patient context
- ``X-FHIR-Refresh-Token`` (optional) — refresh token if ``offline_access`` scope was granted
- ``X-FHIR-Refresh-Url`` (optional) — endpoint for refresh

For Phase 5 the LoopGuard tools read from synthetic FHIR bundles (no live FHIR calls). We
parse the headers, log presence (not values), and stash the parsed `FhirContext` into a
`ContextVar` so the tool handlers can attach the context to audit receipts as proof of
SHARP compliance.
"""

from __future__ import annotations

import logging
from collections.abc import Mapping
from contextvars import ContextVar

from pydantic import BaseModel, ConfigDict

logger = logging.getLogger("loopguard.mcp.fhir")


class FhirContext(BaseModel):
    """Parsed SHARP-on-MCP FHIR context. ``access_token`` is sensitive — never log it."""

    model_config = ConfigDict(extra="forbid")

    server_url: str | None = None
    access_token: str | None = None
    patient_id: str | None = None
    refresh_token: str | None = None
    refresh_url: str | None = None

    def has_any_context(self) -> bool:
        return any(
            v is not None
            for v in (
                self.server_url,
                self.access_token,
                self.patient_id,
                self.refresh_token,
                self.refresh_url,
            )
        )

    def safe_summary(self) -> dict[str, str]:
        """Loggable representation — no token values."""
        return {
            "server_url": self.server_url or "(unset)",
            "patient_id": self.patient_id or "(unset)",
            "access_token_present": "yes" if self.access_token else "no",
            "refresh_token_present": "yes" if self.refresh_token else "no",
        }


_FHIR_CONTEXT_VAR: ContextVar[FhirContext | None] = ContextVar(
    "loopguard_fhir_context", default=None
)


def parse_fhir_headers(headers: Mapping[str, str]) -> FhirContext:
    """Build an ``FhirContext`` from a case-insensitive request-header mapping."""
    # Starlette/FastAPI headers are case-insensitive — Mapping[str, str] is the documented surface.
    return FhirContext(
        server_url=headers.get("x-fhir-server-url"),
        access_token=headers.get("x-fhir-access-token"),
        patient_id=headers.get("x-patient-id"),
        refresh_token=headers.get("x-fhir-refresh-token"),
        refresh_url=headers.get("x-fhir-refresh-url"),
    )


def set_current_fhir_context(ctx: FhirContext) -> None:
    """Stash the parsed context for downstream tool handlers (per-request)."""
    _FHIR_CONTEXT_VAR.set(ctx)
    if ctx.has_any_context():
        logger.info("FHIR context received: %s", ctx.safe_summary())


def get_current_fhir_context() -> FhirContext:
    """Read the current request's FHIR context. Empty FhirContext if no headers were set."""
    ctx = _FHIR_CONTEXT_VAR.get()
    return ctx if ctx is not None else FhirContext()
