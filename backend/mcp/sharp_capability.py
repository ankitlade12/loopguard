"""SHARP-on-MCP capability declaration.

Per `https://docs.promptopinion.ai/fhir-context/mcp-fhir-context` and the official C# sample
at `https://github.com/prompt-opinion/po-community-mcp` (see ``ServiceCollectionExtensions.cs``
and ``FhirContextExtensionModel.cs``), Prompt Opinion's Marketplace Studio expects this
exact wire shape on the ``initialize`` response::

    "result": {
      "capabilities": {
        "extensions": {                           // ← under "extensions", NOT "experimental"
          "ai.promptopinion/fhir-context": {
            "scopes": [                           // ← ARRAY of {name, required}, NOT a dict
              {"name": "patient/Patient.rs", "required": true},
              {"name": "patient/Observation.rs"}
            ]
          }
        }
      }
    }

The Python MCP SDK (mcp 1.27) doesn't have an ``extensions`` field on ``ServerCapabilities``
— it has ``experimental``. But ``ServerCapabilities.model_config = {"extra": "allow"}``, so
we set ``extensions`` as a top-level extra on the model. The Pydantic dump then serializes
it as a sibling of ``tools`` / ``prompts`` / ``resources``.

Scope strings follow SMART-on-FHIR convention. LoopGuard reads:
- Patient (base context — required by any patient-scoped server)
- DiagnosticReport, ServiceRequest (for the trigger evidence)
- Appointment, Communication, Task (for closure verification)
- Observation (for lab-review obligations)

Only ``patient/Patient.rs`` is marked required — without patient context the tools are
inert. Everything else is best-effort.
"""

from __future__ import annotations

from typing import Any

from mcp.server.fastmcp import FastMCP

SHARP_CAPABILITY_KEY = "ai.promptopinion/fhir-context"

# SMART-on-FHIR scope strings. Each is an object with `name` and optional `required`.
LOOPGUARD_FHIR_SCOPES: list[dict[str, Any]] = [
    {"name": "patient/Patient.rs", "required": True},
    {"name": "patient/DiagnosticReport.rs"},
    {"name": "patient/ServiceRequest.rs"},
    {"name": "patient/Appointment.rs"},
    {"name": "patient/Communication.rs"},
    {"name": "patient/Task.rs"},
    {"name": "patient/Observation.rs"},
    {"name": "offline_access"},
]

SHARP_CAPABILITY_PAYLOAD: dict[str, Any] = {
    "scopes": LOOPGUARD_FHIR_SCOPES,
}

SHARP_CAPABILITY: dict[str, Any] = {
    SHARP_CAPABILITY_KEY: SHARP_CAPABILITY_PAYLOAD,
}


def inject_sharp_capability(server: FastMCP) -> None:
    """Advertise the SHARP capability under ``capabilities.extensions`` on every ``initialize``.

    Idempotent — calling twice on the same server has no additional effect beyond the first.
    """
    lowlevel = server._mcp_server
    if getattr(lowlevel, "_sharp_injected", False):
        return

    original_get_capabilities = lowlevel.get_capabilities

    def _get_capabilities_with_sharp(*args: Any, **kwargs: Any) -> Any:
        caps = original_get_capabilities(*args, **kwargs)
        # ServerCapabilities has model_config = {"extra": "allow"}. Use __pydantic_extra__
        # to attach a top-level ``extensions`` field that nests the SHARP key. That matches
        # the JSON shape Prompt Opinion's Marketplace Studio reads.
        if caps.__pydantic_extra__ is None:
            caps.__pydantic_extra__ = {}
        existing_ext = caps.__pydantic_extra__.get("extensions") or {}
        merged_ext = {**existing_ext, **SHARP_CAPABILITY}
        caps.__pydantic_extra__["extensions"] = merged_ext
        return caps

    lowlevel.get_capabilities = _get_capabilities_with_sharp
    lowlevel._sharp_injected = True
