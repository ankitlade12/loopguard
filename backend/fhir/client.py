"""Minimal FHIR Bundle reader for the LoopGuard demo.

Phase 1 ships a JSON-file-backed reader. Phase 2+ may swap this for a real FHIR client (the
public hapi.fhir.org sandbox or a SMART-on-FHIR launch) — the surface stays the same.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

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
            "open": "open_loop_bundle.json",
            "closed": "closed_loop_bundle.json",
            "partial": "partially_closed_bundle.json",
            "open_loop_bundle": "open_loop_bundle.json",
            "closed_loop_bundle": "closed_loop_bundle.json",
            "partially_closed_bundle": "partially_closed_bundle.json",
        }
        return shortcuts.get(name, f"{name}.json")


bundle_reader = FHIRBundleReader()
"""Module-level singleton used by routes and the demo dashboard."""
