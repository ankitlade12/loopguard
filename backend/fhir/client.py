"""FHIR Bundle reader for the LoopGuard demo + live SMART-on-FHIR resolver.

The synthetic reader (``FHIRBundleReader``) loads JSON fixtures from
``backend/fhir/synthetic_bundles/`` and powers the canonical demo. ``resolve_bundle`` is a
unified entry point that prefers a live FHIR server when SHARP-on-MCP context (server URL
+ access token + patient ID) is present, and otherwise falls back to a synthetic bundle by
name. This keeps closure-checker code path-agnostic between fixture and live data.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

from backend.fhir.live_client import LiveFHIRClient, live_fhir_client
from backend.mcp.fhir_headers import FhirContext

logger = logging.getLogger("loopguard.fhir.client")

_BUNDLES_DIR = Path(__file__).parent / "synthetic_bundles"


class FHIRBundleReader:
    """Reads synthetic FHIR Bundles from disk and offers minimal lookup helpers."""

    def __init__(self, bundles_dir: Path | None = None) -> None:
        self._dir = bundles_dir or _BUNDLES_DIR

    def load_bundle(self, name: str) -> dict[str, Any]:
        """Load a bundle by its filename (without `.json`) or by name shortcut.

        Accepts: 'open', 'closed', 'open_loop_bundle', 'closed_loop_bundle', or a full filename.
        """
        filename = self._resolve_filename(name)
        path = self._dir / filename
        if not path.exists():
            raise FileNotFoundError(
                f"FHIR bundle not found at {path}. Available: {[p.name for p in self._dir.glob('*.json')]}"
            )
        with path.open("r", encoding="utf-8") as fh:
            data: dict[str, Any] = json.load(fh)
        if data.get("resourceType") != "Bundle":
            raise ValueError(
                f"File {path.name} is not a FHIR Bundle (resourceType={data.get('resourceType')!r})"
            )
        return data

    @staticmethod
    def find_resources(bundle: dict[str, Any], resource_type: str) -> list[dict[str, Any]]:
        """Return all resources of the given type from the bundle."""
        return [
            entry["resource"]
            for entry in bundle.get("entry", [])
            if entry.get("resource", {}).get("resourceType") == resource_type
        ]

    @staticmethod
    def find_by_reference(bundle: dict[str, Any], reference: str) -> dict[str, Any] | None:
        """Resolve a 'ResourceType/id' reference inside the bundle, or return None."""
        if "/" not in reference:
            return None
        resource_type, resource_id = reference.split("/", 1)
        for entry in bundle.get("entry", []):
            resource: dict[str, Any] = entry.get("resource", {})
            if resource.get("resourceType") == resource_type and resource.get("id") == resource_id:
                return resource
        return None

    @staticmethod
    def _resolve_filename(name: str) -> str:
        if name.endswith(".json"):
            return name
        shortcuts = {
            # Lung-nodule scenario (synthetic-patient-123 / Maya Thompson) — canonical demo
            "open": "open_loop_bundle.json",
            "closed": "closed_loop_bundle.json",
            "partial": "partially_closed_bundle.json",
            "open_loop_bundle": "open_loop_bundle.json",
            "closed_loop_bundle": "closed_loop_bundle.json",
            "partially_closed_bundle": "partially_closed_bundle.json",
            # Critical-lab scenario (synthetic-patient-456 / Robert Chen) — Task-based closure
            "critical_lab_open": "critical_lab_open_bundle.json",
            "critical_lab_closed": "critical_lab_closed_bundle.json",
            # Postpartum-HTN scenario (synthetic-patient-987 / Maria Garcia) — Communication-based closure
            "postpartum_open": "postpartum_open_bundle.json",
            "postpartum_closed": "postpartum_closed_bundle.json",
        }
        return shortcuts.get(name, f"{name}.json")


bundle_reader = FHIRBundleReader()
"""Module-level singleton used by routes and the demo dashboard."""


async def resolve_bundle(
    name: str,
    *,
    fhir_ctx: FhirContext | None = None,
    reader: FHIRBundleReader | None = None,
    live_client: LiveFHIRClient | None = None,
) -> dict[str, Any]:
    """Return a FHIR Bundle from a live server when SHARP-on-MCP context is present, else synthetic.

    Live-mode requirements: ``fhir_ctx.server_url``, ``fhir_ctx.access_token``, AND
    ``fhir_ctx.patient_id`` must all be set. If any are missing, falls back to the named
    synthetic bundle so the demo path is preserved. Live errors propagate as
    ``LiveFhirError`` so the MCP tool handler surfaces a typed failure rather than a
    silent synthetic fallback that would mislead the auditor.
    """
    used_reader = reader or bundle_reader
    if (
        fhir_ctx is not None
        and fhir_ctx.server_url
        and fhir_ctx.access_token
        and fhir_ctx.patient_id
    ):
        used_live = live_client or live_fhir_client
        logger.info(
            "resolve_bundle live path — patient=%s (synthetic name '%s' ignored)",
            fhir_ctx.patient_id,
            name,
        )
        return await used_live.fetch_patient_everything(
            server_url=fhir_ctx.server_url,
            access_token=fhir_ctx.access_token,
            patient_id=fhir_ctx.patient_id,
        )
    logger.info("resolve_bundle synthetic path — name=%s", name)
    return used_reader.load_bundle(name)
