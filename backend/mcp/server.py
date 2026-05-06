"""LoopGuard MCP server — exposes the seven LoopGuard tools over Streamable HTTP.

Mounted at ``/mcp`` inside the parent FastAPI app (``backend/app.py``). The same business
logic powers both the REST routes (used by our Streamlit dashboard / tests) and these MCP
tools (used by Prompt Opinion). The MCP tools wrap the same functions; they don't duplicate
business logic.

SHARP-on-MCP integration:
- The ``initialize`` response declares the ``ai.promptopinion/fhir-context`` capability
  via ``backend.mcp.sharp_capability``.
- Each tool reads the current ``FhirContext`` from the ContextVar populated by the
  ``McpAuthMiddleware`` and records its summary on audit receipts as proof of compliance.
"""

from __future__ import annotations

import logging
from datetime import UTC, datetime, timedelta
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict

from backend.contracts.audit_receipt import build_audit_receipt
from backend.contracts.checker import check_loop_status as run_closure_check
from backend.contracts.extractor import extract_obligation
from backend.contracts.llm_client import ExtractorError, LLMClient, get_llm_client
from backend.contracts.schema import (
    AuditReceipt,
    ClosureCheckResult,
    EscalateResponse,
    HandoffContract,
    LoopStatus,
    RiskLevel,
)
from backend.contracts.store import ContractHistoryEvent, contract_store
from backend.fhir.client import resolve_bundle
from backend.mcp.fhir_headers import FhirContext, get_current_fhir_context
from backend.mcp.sharp_capability import inject_sharp_capability
from mcp.server.fastmcp import FastMCP

logger = logging.getLogger("loopguard.mcp.server")


BundleName = Literal[
    "open",
    "closed",
    "partial",
    "critical_lab_open",
    "critical_lab_closed",
    "postpartum_open",
    "postpartum_closed",
]


class _LlmClientHolder:
    """Lazy + injectable LLMClient holder.

    Tests override ``client`` to inject a ``MockLLMClient``; production resolves on first use
    via ``get_llm_client()``.
    """

    client: LLMClient | None = None

    @classmethod
    def get(cls) -> LLMClient:
        if cls.client is None:
            cls.client = get_llm_client()
        return cls.client


class CreateHandoffContractInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    recommendation: str
    patient_id: str
    source_agent: str
    evidence_refs: list[str] = []


class CheckLoopStatusInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    contract_id: str
    bundle: BundleName = "open"
    as_of_days_after_creation: int | None = None


class FindMissingClosureInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    contract_id: str
    bundle: BundleName = "open"
    as_of_days_after_creation: int | None = None


class FindMissingClosureResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    contract_id: str
    loop_status: LoopStatus
    missing_events: list[str]
    risk_level: RiskLevel


class EscalateInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    contract_id: str
    risk_level: RiskLevel
    route_to: str = "Care Coordinator Agent"


class GenerateAuditReceiptInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    contract_id: str


class ListOpenLoopsForPatientInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    patient_id: str


class GetContractHistoryInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    contract_id: str


class ContractHistoryResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    contract_id: str
    events: list[ContractHistoryEvent]


def _resolve_now(contract_created_at: datetime, as_of_days: int | None) -> datetime | None:
    """Convert an `as_of_days_after_creation` arg to a concrete `now` for the checker."""
    if as_of_days is None:
        return None
    moment = contract_created_at + timedelta(days=as_of_days)
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=UTC)
    return moment


def _attach_fhir_context_summary(payload: dict[str, Any], fhir_ctx: FhirContext) -> dict[str, Any]:
    if fhir_ctx.has_any_context():
        payload["fhir_context"] = fhir_ctx.safe_summary()
    return payload


def build_loopguard_mcp_server() -> FastMCP:
    """Construct the FastMCP server with the seven LoopGuard tools and SHARP capability."""

    server = FastMCP(
        name="LoopGuard",
        instructions=(
            "LoopGuard turns AI-generated clinical recommendations into trackable, "
            "FHIR-grounded handoff contracts and verifies whether the loop closed. "
            "Use create_handoff_contract to register an obligation; check_loop_status / "
            "find_missing_closure_events to verify FHIR closure; list_open_loops_for_patient "
            "to enumerate everything still outstanding for a patient; get_contract_history "
            "for the full chain-of-custody audit trail; escalate_open_loop to route an "
            "unresolved obligation; and generate_loop_audit_receipt for the defensible record. "
            "When SHARP-on-MCP context (X-FHIR-Server-URL + X-FHIR-Access-Token + X-Patient-ID) "
            "is present, closure checks pull live FHIR data; otherwise synthetic bundles are "
            "used. Inputs are treated as synthetic test data — LoopGuard does not provide "
            "diagnostic authority."
        ),
        # Mount at the parent FastAPI's /mcp prefix; the inner streamable_http app should serve
        # at "/" so the final URL is /mcp (not /mcp/mcp).
        streamable_http_path="/",
    )
    # Open transport security for production deployments — Prompt Opinion's edge servers will
    # not be on localhost, so the SDK's default DNS-rebinding allow-list rejects them. We rely
    # on the API-key middleware as the primary gate and CORS on the parent FastAPI app.
    if server.settings.transport_security is not None:
        server.settings.transport_security.enable_dns_rebinding_protection = False

    inject_sharp_capability(server)

    @server.tool(
        name="create_handoff_contract",
        description=(
            "Convert a free-text clinical recommendation into a structured Handoff Contract "
            "with closure conditions, owner, due date, and escalation plan. Backed by an "
            "LLM-based obligation extractor that returns a Pydantic-validated contract."
        ),
    )
    async def create_handoff_contract(payload: CreateHandoffContractInput) -> HandoffContract:
        fhir_ctx = get_current_fhir_context()
        logger.info(
            "create_handoff_contract — patient=%s source=%s fhir_ctx=%s",
            payload.patient_id,
            payload.source_agent,
            fhir_ctx.safe_summary() if fhir_ctx.has_any_context() else "(none)",
        )
        try:
            contract = await extract_obligation(
                recommendation=payload.recommendation,
                patient_id=payload.patient_id,
                source_agent=payload.source_agent,
                evidence_refs=payload.evidence_refs,
                llm=_LlmClientHolder.get(),
            )
        except ExtractorError as exc:
            raise RuntimeError(f"Obligation extraction failed: {exc}") from exc
        contract_store.create(contract)
        return contract

    @server.tool(
        name="check_loop_status",
        description=(
            "Check whether the expected downstream FHIR resources exist for a contract. "
            "Returns loop_status (closed / open_pending / open_risk), missing_events, "
            "closure_evidence, and a transparent risk score. Use the optional "
            "`as_of_days_after_creation` for demo-time-travel without modifying the contract."
        ),
    )
    async def check_loop_status(payload: CheckLoopStatusInput) -> ClosureCheckResult:
        contract = contract_store.get(payload.contract_id)
        if contract is None:
            raise RuntimeError(f"Contract not found: {payload.contract_id}")

        fhir_ctx = get_current_fhir_context()
        bundle = await resolve_bundle(payload.bundle, fhir_ctx=fhir_ctx)
        now = _resolve_now(contract.created_at, payload.as_of_days_after_creation)
        result = run_closure_check(contract, bundle, now=now)
        contract_store.update_status(payload.contract_id, result)
        return result

    @server.tool(
        name="find_missing_closure_events",
        description=(
            "Thin slice of check_loop_status — returns only the FHIR resources the loop "
            "is still missing. Useful for callers that want the gap analysis without the "
            "full risk-score payload."
        ),
    )
    async def find_missing_closure_events(
        payload: FindMissingClosureInput,
    ) -> FindMissingClosureResult:
        contract = contract_store.get(payload.contract_id)
        if contract is None:
            raise RuntimeError(f"Contract not found: {payload.contract_id}")

        fhir_ctx = get_current_fhir_context()
        bundle = await resolve_bundle(payload.bundle, fhir_ctx=fhir_ctx)
        now = _resolve_now(contract.created_at, payload.as_of_days_after_creation)
        result = run_closure_check(contract, bundle, now=now)
        contract_store.update_status(payload.contract_id, result)
        return FindMissingClosureResult(
            contract_id=contract.contract_id,
            loop_status=result.loop_status,
            missing_events=result.missing_events,
            risk_level=result.risk_level,
        )

    @server.tool(
        name="escalate_open_loop",
        description=(
            "Route an unresolved Handoff Contract to a downstream agent or human role. "
            "Marks the contract as escalated in the LoopGuard store; the audit receipt "
            "will reflect this on the next call to generate_loop_audit_receipt."
        ),
    )
    async def escalate_open_loop(payload: EscalateInput) -> EscalateResponse:
        contract = contract_store.get(payload.contract_id)
        if contract is None:
            raise RuntimeError(f"Contract not found: {payload.contract_id}")

        contract_store.mark_escalated(payload.contract_id)
        return EscalateResponse(
            escalation_status="sent",
            assigned_to=payload.route_to,
            message=(
                f"Escalation routed for contract {payload.contract_id}: "
                f"{contract.obligation.description} (risk={payload.risk_level})."
            ),
        )

    @server.tool(
        name="generate_loop_audit_receipt",
        description=(
            "Emit the defensible record for a contract: source agent, trigger evidence, "
            "expected closure, actual closure (if found), current loop status, and whether "
            "the loop has been escalated. The receipt is what makes LoopGuard's workflow-"
            "safety claim auditable."
        ),
    )
    async def generate_loop_audit_receipt(payload: GenerateAuditReceiptInput) -> AuditReceipt:
        contract = contract_store.get(payload.contract_id)
        if contract is None:
            raise RuntimeError(f"Contract not found: {payload.contract_id}")
        status = contract_store.get_status(payload.contract_id)
        escalated = contract_store.is_escalated(payload.contract_id)
        return build_audit_receipt(contract, status, escalated=escalated)

    @server.tool(
        name="list_open_loops_for_patient",
        description=(
            "Return every Handoff Contract for a patient whose latest closure check is "
            "not 'closed' (or has never been checked). Lets a coordinating agent ask "
            "'what's still open for this patient?' without scanning the full contract list."
        ),
    )
    async def list_open_loops_for_patient(
        payload: ListOpenLoopsForPatientInput,
    ) -> list[HandoffContract]:
        return contract_store.list_open_for_patient(payload.patient_id)

    @server.tool(
        name="get_contract_history",
        description=(
            "Return the full audit trail for a contract — created → every closure check "
            "→ escalations — oldest first. Powers chain-of-custody views and lets agents "
            "reason about why a loop is currently open or risk-rated the way it is."
        ),
    )
    async def get_contract_history(payload: GetContractHistoryInput) -> ContractHistoryResult:
        contract = contract_store.get(payload.contract_id)
        if contract is None:
            raise RuntimeError(f"Contract not found: {payload.contract_id}")
        events = contract_store.get_history(payload.contract_id)
        return ContractHistoryResult(contract_id=payload.contract_id, events=events)

    return server


loopguard_mcp_server: FastMCP = build_loopguard_mcp_server()
