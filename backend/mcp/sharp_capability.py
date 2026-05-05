"""SHARP-on-MCP capability declaration.

Per `https://sharponmcp.com` and `https://docs.promptopinion.ai/fhir-context/mcp-fhir-context`,
an MCP server that wants to receive FHIR context from Prompt Opinion must declare the
`ai.promptopinion/fhir-context` capability in its ``initialize`` response. The capability
lists the FHIR scopes the server needs and which are required.

**Where the capability has to appear:** Prompt Opinion's Marketplace Studio reads the
capability at the **top level** of ``result.capabilities`` (as a sibling of ``tools`` /
``prompts`` / ``resources``), NOT under ``experimental``. The ``ServerCapabilities`` Pydantic
model in the MCP SDK is configured with ``extra="allow"``, so we can set the SHARP key as an
extra field. We do this by wrapping the lowlevel server's ``get_capabilities()`` to add the
extra after the SDK builds the standard model.

We ALSO inject the capability under ``experimental.ai.promptopinion/fhir-context`` for any
generic MCP consumer that follows the spec convention for vendor extensions. Both placements
cost nothing and keep us compatible with both interpretations.
"""

from __future__ import annotations

from typing import Any

from mcp.server.fastmcp import FastMCP

SHARP_CAPABILITY_KEY = "ai.promptopinion/fhir-context"

LOOPGUARD_FHIR_SCOPES: dict[str, dict[str, Any]] = {
    # LoopGuard reads Appointment, Communication, Task, Observation, DiagnosticReport for the
    # patient identified by X-Patient-ID; we declare patient/*.read as required.
    "patient/*.read": {"required": True},
}

SHARP_CAPABILITY_PAYLOAD: dict[str, Any] = {
    "scopes": LOOPGUARD_FHIR_SCOPES,
}

SHARP_CAPABILITY: dict[str, Any] = {
    SHARP_CAPABILITY_KEY: SHARP_CAPABILITY_PAYLOAD,
}


def inject_sharp_capability(server: FastMCP) -> None:
    """Advertise the SHARP capability at both the top level of ``capabilities`` and under
    ``capabilities.experimental``.

    Idempotent — calling twice on the same server has no additional effect beyond the first.
    """
    lowlevel = server._mcp_server
    if getattr(lowlevel, "_sharp_injected", False):
        return

    # Path 1: top-level extra on `capabilities` (what Prompt Opinion's Marketplace Studio
    # reads to flag "FHIR Context Ext Enabled: Yes").
    original_get_capabilities = lowlevel.get_capabilities

    def _get_capabilities_with_sharp(*args: Any, **kwargs: Any) -> Any:
        caps = original_get_capabilities(*args, **kwargs)
        # ServerCapabilities has model_config = {"extra": "allow"} — set the extra field via
        # __pydantic_extra__ so it survives JSON serialization at the top level.
        if caps.__pydantic_extra__ is None:
            caps.__pydantic_extra__ = {}
        caps.__pydantic_extra__[SHARP_CAPABILITY_KEY] = SHARP_CAPABILITY_PAYLOAD
        return caps

    lowlevel.get_capabilities = _get_capabilities_with_sharp

    # Path 2: also place under ``experimental`` for any consumer that follows the MCP-spec
    # convention for vendor extensions.
    original_create_init = lowlevel.create_initialization_options

    def _create_with_sharp(*args: Any, **kwargs: Any) -> Any:
        existing = kwargs.get("experimental_capabilities") or {}
        merged = {**existing, **SHARP_CAPABILITY}
        kwargs["experimental_capabilities"] = merged
        return original_create_init(*args, **kwargs)

    lowlevel.create_initialization_options = _create_with_sharp
    lowlevel._sharp_injected = True
