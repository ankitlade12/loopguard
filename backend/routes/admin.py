"""POST /admin/reset — wipe the in-memory contract store for clean demo recordings.

The store accumulates contracts across dry runs (it is process-local), so before recording
the canonical video we need a zeroed store. The endpoint is gated by the same
``X-LoopGuard-API-Key`` header the MCP layer uses. If no key is configured we refuse to
run rather than silently wipe state.
"""

from __future__ import annotations

import hmac
import logging

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, ConfigDict

from backend.config import settings
from backend.contracts.store import contract_store

logger = logging.getLogger("loopguard.routes.admin")

router = APIRouter(prefix="/admin", tags=["admin"])


class ResetResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: str
    cleared: bool


@router.post("/reset", response_model=ResetResponse)
async def reset(request: Request) -> ResetResponse:
    configured_key = settings.loopguard_api_key
    if not configured_key:
        raise HTTPException(
            status_code=503,
            detail="LOOPGUARD_API_KEY is not configured; refusing to reset.",
        )
    header_name = settings.loopguard_api_key_header_name
    presented = request.headers.get(header_name)
    if not presented or not hmac.compare_digest(presented, configured_key):
        raise HTTPException(
            status_code=401,
            detail=f"Invalid or missing {header_name}.",
        )
    contract_store.clear()
    logger.info("Contract store cleared via /admin/reset")
    return ResetResponse(status="ok", cleared=True)
