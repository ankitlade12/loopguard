"""Verify the SHARP-on-MCP capability declaration is injected into the initialize response.

The capability is the integration contract with Prompt Opinion — if it isn't advertised at
``ai.promptopinion/fhir-context`` with ``patient/*.read`` marked required, the platform will
not pass FHIR context headers through.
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

    def test_required_scope_present(self) -> None:
        assert LOOPGUARD_FHIR_SCOPES["patient/*.read"]["required"] is True

    def test_capability_dict_structure(self) -> None:
        assert SHARP_CAPABILITY[SHARP_CAPABILITY_KEY]["scopes"] == LOOPGUARD_FHIR_SCOPES


@pytest.mark.unit
class TestInjectSharpCapability:
    def test_inject_advertises_capability_at_top_level(self) -> None:
        """Prompt Opinion's Marketplace reads the SHARP key as a top-level sibling of `tools` /
        `prompts` / `resources` — not under `experimental`. This is the load-bearing test."""
        server = FastMCP(name="test-server")
        inject_sharp_capability(server)
        opts = server._mcp_server.create_initialization_options()
        dumped = opts.capabilities.model_dump(mode="json", exclude_none=True)
        assert (
            SHARP_CAPABILITY_KEY in dumped
        ), f"SHARP key missing at top level. Got keys: {sorted(dumped.keys())}"
        assert dumped[SHARP_CAPABILITY_KEY]["scopes"]["patient/*.read"]["required"] is True

    def test_inject_also_advertises_via_experimental_for_spec_compliance(self) -> None:
        """Generic MCP consumers may look under ``experimental`` for vendor extensions."""
        server = FastMCP(name="test-server")
        inject_sharp_capability(server)
        opts = server._mcp_server.create_initialization_options()
        experimental = opts.capabilities.experimental
        assert experimental is not None
        assert SHARP_CAPABILITY_KEY in experimental
        assert experimental[SHARP_CAPABILITY_KEY]["scopes"]["patient/*.read"]["required"] is True

    def test_inject_is_idempotent(self) -> None:
        server = FastMCP(name="test-server")
        inject_sharp_capability(server)
        inject_sharp_capability(server)  # second call no-ops
        opts = server._mcp_server.create_initialization_options()
        dumped = opts.capabilities.model_dump(mode="json", exclude_none=True)
        assert SHARP_CAPABILITY_KEY in dumped
        assert dumped[SHARP_CAPABILITY_KEY]["scopes"]["patient/*.read"]["required"] is True


@pytest.mark.unit
class TestLoopGuardServerHasCapability:
    def test_module_level_server_advertises_sharp_top_level(self) -> None:
        opts = loopguard_mcp_server._mcp_server.create_initialization_options()
        dumped = opts.capabilities.model_dump(mode="json", exclude_none=True)
        assert SHARP_CAPABILITY_KEY in dumped
        assert dumped[SHARP_CAPABILITY_KEY]["scopes"]["patient/*.read"]["required"] is True

    def test_module_level_server_advertises_sharp_in_experimental(self) -> None:
        opts = loopguard_mcp_server._mcp_server.create_initialization_options()
        experimental = opts.capabilities.experimental
        assert experimental is not None
        assert SHARP_CAPABILITY_KEY in experimental
        assert experimental[SHARP_CAPABILITY_KEY]["scopes"]["patient/*.read"]["required"] is True
