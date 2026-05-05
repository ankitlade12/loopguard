"""Seed the LoopGuard contract store from a synthetic FHIR Bundle.

Reads a Bundle by name (``open`` / ``closed``) or path, extracts the canonical
DiagnosticReport.conclusion as the source recommendation, and POSTs to /api/contracts. Useful
for warming up the demo before recording the video.

Usage:
    uv run python scripts/load_fhir_bundle.py --bundle open
    uv run python scripts/load_fhir_bundle.py --bundle closed --base-url http://localhost:8000
"""

from __future__ import annotations

import argparse
import json
import sys
from typing import Any

import httpx
from backend.fhir.client import FHIRBundleReader

_DEFAULT_BASE_URL = "http://localhost:8000"
_RADIOLOGY_AGENT = "Radiology Follow-Up Agent"


def _extract_recommendation(bundle: dict[str, Any]) -> tuple[str, str, list[str]]:
    """Return (recommendation_text, patient_id, evidence_refs) from a bundle."""
    reader = FHIRBundleReader()

    diagnostic_reports = reader.find_resources(bundle, "DiagnosticReport")
    if not diagnostic_reports:
        raise ValueError("Bundle has no DiagnosticReport — cannot derive recommendation.")
    report = diagnostic_reports[0]
    conclusion = report.get("conclusion")
    if not conclusion:
        raise ValueError(f"DiagnosticReport/{report.get('id')} has no conclusion text.")

    patient_id = ""
    subject_ref = report.get("subject", {}).get("reference", "")
    if subject_ref.startswith("Patient/"):
        patient_id = subject_ref.split("/", 1)[1]
    if not patient_id:
        patients = reader.find_resources(bundle, "Patient")
        if not patients:
            raise ValueError("Bundle has no Patient resource.")
        patient_id = patients[0]["id"]

    evidence_refs = [f"DiagnosticReport/{report['id']}"]
    return conclusion, patient_id, evidence_refs


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--bundle",
        default="open",
        help="Bundle shortcut ('open' / 'closed') or filename. Default: open.",
    )
    parser.add_argument(
        "--base-url",
        default=_DEFAULT_BASE_URL,
        help=f"FastAPI base URL. Default: {_DEFAULT_BASE_URL}",
    )
    parser.add_argument(
        "--source-agent",
        default=_RADIOLOGY_AGENT,
        help=f"Source agent name. Default: {_RADIOLOGY_AGENT!r}",
    )
    args = parser.parse_args()

    reader = FHIRBundleReader()
    bundle = reader.load_bundle(args.bundle)
    recommendation, patient_id, evidence_refs = _extract_recommendation(bundle)

    payload = {
        "patient_id": patient_id,
        "source_agent": args.source_agent,
        "recommendation": recommendation,
        "evidence_refs": evidence_refs,
    }

    print(f"POST {args.base_url}/api/contracts")
    print(f"  patient_id     = {patient_id}")
    print(f"  source_agent   = {args.source_agent}")
    print(f"  recommendation = {recommendation!r}")
    print(f"  evidence_refs  = {evidence_refs}")

    try:
        resp = httpx.post(
            f"{args.base_url}/api/contracts",
            json=payload,
            timeout=10.0,
        )
    except httpx.ConnectError as exc:
        print(f"\nERROR: Could not connect to {args.base_url}. Is `make dev` running?")
        print(f"  {exc}")
        return 2

    if resp.status_code >= 400:
        print(f"\nServer returned {resp.status_code}: {resp.text}")
        return 1

    contract = resp.json()
    print("\nContract created:")
    print(json.dumps(contract, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
