"""API-key authentication + FHIR-header propagation middleware for the MCP endpoint.

Prompt Opinion authenticates to LoopGuard's MCP server via a configurable HTTP header
(default name: ``X-LoopGuard-API-Key``). This middleware:

1. Rejects requests under ``/mcp`` that lack a valid API key — returns 401 with a typed
   error body, never a plain "Internal Server Error".
2. Parses the SHARP ``X-FHIR-*`` headers and stashes the parsed ``FhirContext`` into a
   ``ContextVar`` so MCP tool handlers can read it without re-parsing.

Other paths (``/health``, ``/api/contracts/*``) are not gated — they're for our own dashboard
and tests.
"""

from __future__ import annotations

import hmac
import logging
from typing import Final

from fastapi import Request
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.responses import Response

from backend.config import settings
from backend.mcp.fhir_headers import parse_fhir_headers, set_current_fhir_context

logger = logging.getLogger("loopguard.mcp.auth")

_PROTECTED_PATH_PREFIX: Final[str] = "/mcp"


class McpAuthMiddleware(BaseHTTPMiddleware):
    """Per-request gate for MCP traffic + FHIR-context plumbing.

    Configuration:
      - ``settings.loopguard_api_key`` is the expected secret. If unset (None or empty),
        the middleware logs a WARNING once per process and lets requests through — useful
        for local dev. **Always set the env var in Render**.
      - ``settings.loopguard_api_key_header_name`` selects the header name; defaults to
        the value documented in the Prompt Opinion Marketplace Studio form
        (``X-LoopGuard-API-Key``).
    """

    _unauth_warning_emitted = False

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        if not request.url.path.startswith(_PROTECTED_PATH_PREFIX):
            return await call_next(request)

        # API-key check (only if a key is configured)
        configured_key = settings.loopguard_api_key
        header_name = settings.loopguard_api_key_header_name
        if configured_key:
            presented = request.headers.get(header_name)
            if not presented or not hmac.compare_digest(presented, configured_key):
                logger.warning(
                    "Rejected /mcp request: missing or invalid %s header",
                    header_name,
                )
                return JSONResponse(
                    status_code=401,
                    content={
                        "detail": (
                            f"Invalid or missing {header_name}. "
                            "Provide the API key issued at MCP server registration."
                        )
                    },
                )
        else:
            if not McpAuthMiddleware._unauth_warning_emitted:
                logger.warning(
                    "LOOPGUARD_API_KEY is unset — /mcp is unauthenticated. "
                    "Set the env var in production."
                )
                McpAuthMiddleware._unauth_warning_emitted = True

        # Parse + stash SHARP FHIR context so the tool handlers can read it
        fhir_ctx = parse_fhir_headers(request.headers)
        set_current_fhir_context(fhir_ctx)

        return await call_next(request)
