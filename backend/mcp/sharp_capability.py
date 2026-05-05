"""SHARP-on-MCP capability declaration.

Per `https://sharponmcp.com` and `https://docs.promptopinion.ai/fhir-context/mcp-fhir-context`,
an MCP server that wants to receive FHIR context from Prompt Opinion must declare the
`ai.promptopinion/fhir-context` capability in its `initialize` response. The capability lists
the FHIR scopes the server needs and which are required.

The MCP spec routes this kind of vendor-specific capability through the standard
`experimental` capabilities slot. FastMCP does not currently expose a setter for that slot,
so we monkey-patch the underlying lowlevel server's `create_initialization_options` to inject
our SHARP capability on every connection.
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

SHARP_CAPABILITY: dict[str, Any] = {
    SHARP_CAPABILITY_KEY: {
        "scopes": LOOPGUARD_FHIR_SCOPES,
    }
}


def inject_sharp_capability(server: FastMCP) -> None:
    """Wrap the underlying lowlevel server's `create_initialization_options` to advertise SHARP.

    Idempotent — calling twice on the same server has no additional effect beyond the first.
    """
    lowlevel = server._mcp_server
    if getattr(lowlevel, "_sharp_injected", False):
        return

    original = lowlevel.create_initialization_options

    def _create_with_sharp(*args: Any, **kwargs: Any) -> Any:
        existing = kwargs.get("experimental_capabilities") or {}
        merged = {**existing, **SHARP_CAPABILITY}
        kwargs["experimental_capabilities"] = merged
        return original(*args, **kwargs)

    lowlevel.create_initialization_options = _create_with_sharp
    lowlevel._sharp_injected = True
