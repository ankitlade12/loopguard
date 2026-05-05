"""LoopGuard FastAPI application entrypoint."""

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
from backend.routes import audit_receipt, contracts, escalate, status

logger = logging.getLogger("loopguard")
logging.basicConfig(level=getattr(logging, settings.log_level.upper(), logging.INFO))


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    """Lifecycle hook — Phase 3+ wires LLM clients here; Phase 1 just logs startup."""
    logger.info(
        "LoopGuard starting up (env=%s, llm_model=%s, version=%s)",
        settings.loopguard_env,
        settings.llm_model,
        __version__,
    )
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
    }


app.include_router(contracts.router)
app.include_router(status.router)
app.include_router(escalate.router)
app.include_router(audit_receipt.router)
