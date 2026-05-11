"""LoopGuard FastAPI application entrypoint.

Serves three things from a single ASGI app:
- ``/health`` — keep-warm + Render health check
- ``/api/contracts/*`` — REST routes used by our Streamlit dashboard, scripts, and tests
- ``/mcp`` — MCP server (Streamable HTTP) called by Prompt Opinion's Marketplace runtime

The MCP endpoint is gated by the ``McpAuthMiddleware`` (API-key header check + SHARP FHIR
header parsing). REST routes stay open for our internal callers.
"""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from backend import __version__
from backend.config import settings
from backend.contracts.llm_client import ExtractorError
from backend.mcp.auth import McpAuthMiddleware
from backend.mcp.server import loopguard_mcp_server
from backend.routes import admin, audit_receipt, contracts, escalate, status

logger = logging.getLogger("loopguard")
logging.basicConfig(level=getattr(logging, settings.log_level.upper(), logging.INFO))


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    """Run the MCP session manager for the duration of the FastAPI app lifecycle.

    FastMCP's ``streamable_http_app()`` registers its own lifespan, but mounted sub-apps don't
    inherit the parent's startup hooks — Starlette's documented behavior. We hoist the session
    manager into the parent lifespan so sessions stay alive while we serve REST + MCP from the
    same process.
    """
    logger.info(
        "LoopGuard starting up (env=%s, llm_model=%s, version=%s, mcp_auth=%s)",
        settings.loopguard_env,
        settings.llm_model,
        __version__,
        "configured" if settings.loopguard_api_key else "DISABLED (set LOOPGUARD_API_KEY)",
    )
    async with loopguard_mcp_server.session_manager.run():
        yield
    logger.info("LoopGuard shutting down")


app = FastAPI(
    title="LoopGuard",
    description=(
        "Healthcare A2A/MCP agent that turns AI-generated clinical recommendations into "
        "trackable FHIR-grounded handoff contracts."
    ),
    version=__version__,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://localhost:8501",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_middleware(McpAuthMiddleware)


@app.exception_handler(ExtractorError)
async def _extractor_error_handler(_: Request, exc: ExtractorError) -> JSONResponse:
    """Map missing-LLM-config and extraction failures to 422, never 500."""
    return JSONResponse(status_code=422, content={"detail": str(exc)})


@app.get("/health", tags=["meta"])
async def health() -> dict[str, Any]:
    return {
        "status": "ok",
        "version": __version__,
        "env": settings.loopguard_env,
        "mcp_auth": "configured" if settings.loopguard_api_key else "disabled",
    }


app.include_router(contracts.router)
app.include_router(status.router)
app.include_router(escalate.router)
app.include_router(audit_receipt.router)
app.include_router(admin.router)

# Mount the MCP server LAST so its catch-all route doesn't shadow the REST endpoints above.
app.mount("/mcp", loopguard_mcp_server.streamable_http_app())
