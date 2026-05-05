"""Verify the SHARP-on-MCP capability declaration is injected into the initialize response.

The capability is the integration contract with Prompt Opinion. Per the official docs at
``https://docs.promptopinion.ai/fhir-context/mcp-fhir-context`` and the C# reference server
``https://github.com/prompt-opinion/po-community-mcp``, Marketplace Studio reads the key at
``capabilities.extensions["ai.promptopinion/fhir-context"]`` with ``scopes`` as an array of
``{name, required}`` objects.
"""

from __future__ import annotations

import pytest

from backend.mcp.server import loopguard_mcp_server
from backend.mcp.sharp_capability import (
    LOOPGUARD_FHIR_SCOPES,
    SHARP_CAPABILITY,
    SHARP_CAPABILITY_KEY,
    inject_sharp_capability,
)
from mcp.server.fastmcp import FastMCP


@pytest.mark.unit
class TestSharpCapabilityShape:
    def test_capability_key_matches_spec(self) -> None:
        assert SHARP_CAPABILITY_KEY == "ai.promptopinion/fhir-context"

    def test_scopes_is_a_list(self) -> None:
        """SHARP scopes is an ARRAY of {name, required} objects, not a dict."""
        assert isinstance(LOOPGUARD_FHIR_SCOPES, list)
        for scope in LOOPGUARD_FHIR_SCOPES:
            assert "name" in scope, f"scope missing 'name': {scope}"
            assert isinstance(scope["name"], str)
            if "required" in scope:
                assert isinstance(scope["required"], bool)

    def test_patient_read_is_required(self) -> None:
        patient_scope = next(s for s in LOOPGUARD_FHIR_SCOPES if s["name"] == "patient/Patient.rs")
        assert patient_scope.get("required") is True

    def test_loopguard_specific_resources_declared(self) -> None:
        """Each FHIR resource the closure checker reads must have a declared scope."""
        names = {s["name"] for s in LOOPGUARD_FHIR_SCOPES}
        for required_resource in (
            "patient/Patient.rs",
            "patient/DiagnosticReport.rs",
            "patient/ServiceRequest.rs",
            "patient/Appointment.rs",
            "patient/Communication.rs",
            "patient/Task.rs",
            "patient/Observation.rs",
        ):
            assert required_resource in names, f"missing scope: {required_resource}"

    def test_capability_dict_wraps_scopes(self) -> None:
        assert SHARP_CAPABILITY[SHARP_CAPABILITY_KEY]["scopes"] == LOOPGUARD_FHIR_SCOPES


@pytest.mark.unit
class TestInjectSharpCapability:
    def test_inject_places_capability_under_extensions(self) -> None:
        """Load-bearing assertion: capability appears at capabilities.extensions[KEY],
        which is what Prompt Opinion's Marketplace Studio reads."""
        server = FastMCP(name="test-server")
        inject_sharp_capability(server)
        opts = server._mcp_server.create_initialization_options()
        dumped = opts.capabilities.model_dump(mode="json", exclude_none=True)
        assert (
            "extensions" in dumped
        ), f"'extensions' field missing. Got top-level keys: {sorted(dumped.keys())}"
        assert (
            SHARP_CAPABILITY_KEY in dumped["extensions"]
        ), f"SHARP key missing under 'extensions'. Got: {list(dumped['extensions'].keys())}"
        sharp = dumped["extensions"][SHARP_CAPABILITY_KEY]
        # scopes is a list of dicts
        assert isinstance(sharp["scopes"], list)
        assert any(
            s["name"] == "patient/Patient.rs" and s.get("required") is True for s in sharp["scopes"]
        )

    def test_inject_does_not_pollute_experimental(self) -> None:
        """Old (wrong) placement under ``experimental`` is removed — the docs say
        ``extensions``, not ``experimental``."""
        server = FastMCP(name="test-server")
        inject_sharp_capability(server)
        opts = server._mcp_server.create_initialization_options()
        experimental = opts.capabilities.experimental or {}
        assert SHARP_CAPABILITY_KEY not in experimental, (
            "SHARP must be under 'extensions', not 'experimental' — "
            "Prompt Opinion Marketplace Studio reads the former and treats the latter as "
            "unrelated. If you need spec-compliant duplication, do it deliberately."
        )

    def test_inject_is_idempotent(self) -> None:
        server = FastMCP(name="test-server")
        inject_sharp_capability(server)
        inject_sharp_capability(server)  # second call no-ops
        opts = server._mcp_server.create_initialization_options()
        dumped = opts.capabilities.model_dump(mode="json", exclude_none=True)
        assert SHARP_CAPABILITY_KEY in dumped["extensions"]


@pytest.mark.unit
class TestLoopGuardServerHasCapability:
    def test_module_level_server_advertises_sharp_under_extensions(self) -> None:
        opts = loopguard_mcp_server._mcp_server.create_initialization_options()
        dumped = opts.capabilities.model_dump(mode="json", exclude_none=True)
        assert "extensions" in dumped
        assert SHARP_CAPABILITY_KEY in dumped["extensions"]
        sharp = dumped["extensions"][SHARP_CAPABILITY_KEY]
        assert isinstance(sharp["scopes"], list)
        assert any(
            s["name"] == "patient/Patient.rs" and s.get("required") is True for s in sharp["scopes"]
        )
