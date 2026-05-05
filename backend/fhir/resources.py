"""Minimal Pydantic shapes for the FHIR R4 resource subset LoopGuard reads.

This is intentionally NOT a full FHIR implementation — it's the smallest typed surface that
covers the canonical lung-nodule demo and the open vs closed bundle transitions. `extra="allow"`
lets unknown FHIR keys pass through without validation noise; we only assert the fields the
closure checker depends on.

Phase 2 may swap these for the `fhir.resources` library if a richer typed surface is needed.
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class FHIRMetaTag(BaseModel):
    """A FHIR Meta tag — used to mark resources as test/synthetic data (HTEST)."""

    model_config = ConfigDict(extra="allow")

    system: str
    code: str
    display: str | None = None


class FHIRMeta(BaseModel):
    model_config = ConfigDict(extra="allow")

    tag: list[FHIRMetaTag] = Field(default_factory=list)


class FHIRReference(BaseModel):
    """A FHIR Reference like {'reference': 'Patient/synthetic-patient-123'}."""

    model_config = ConfigDict(extra="allow")

    reference: str


class FHIRCodeableConcept(BaseModel):
    model_config = ConfigDict(extra="allow")

    text: str | None = None
    coding: list[dict[str, Any]] = Field(default_factory=list)


class FHIRPatient(BaseModel):
    model_config = ConfigDict(extra="allow")

    resourceType: Literal["Patient"] = "Patient"
    id: str
    name: list[dict[str, Any]] | None = None
    meta: FHIRMeta | None = None


class FHIRDiagnosticReport(BaseModel):
    model_config = ConfigDict(extra="allow")

    resourceType: Literal["DiagnosticReport"] = "DiagnosticReport"
    id: str
    status: str
    code: FHIRCodeableConcept
    conclusion: str | None = None
    subject: FHIRReference | None = None
    meta: FHIRMeta | None = None


class FHIRServiceRequest(BaseModel):
    model_config = ConfigDict(extra="allow")

    resourceType: Literal["ServiceRequest"] = "ServiceRequest"
    id: str
    status: str
    intent: str
    code: FHIRCodeableConcept
    reasonReference: list[FHIRReference] = Field(default_factory=list)
    subject: FHIRReference | None = None
    meta: FHIRMeta | None = None


class FHIRAppointment(BaseModel):
    model_config = ConfigDict(extra="allow")

    resourceType: Literal["Appointment"] = "Appointment"
    id: str
    status: str
    serviceCategory: list[FHIRCodeableConcept] = Field(default_factory=list)
    specialty: list[FHIRCodeableConcept] = Field(default_factory=list)
    participant: list[dict[str, Any]] = Field(default_factory=list)
    meta: FHIRMeta | None = None


class FHIRTask(BaseModel):
    model_config = ConfigDict(extra="allow")

    resourceType: Literal["Task"] = "Task"
    id: str
    status: str
    intent: str
    code: FHIRCodeableConcept | None = None
    for_: FHIRReference | None = Field(default=None, alias="for")
    meta: FHIRMeta | None = None


class FHIRCommunication(BaseModel):
    model_config = ConfigDict(extra="allow")

    resourceType: Literal["Communication"] = "Communication"
    id: str
    status: str
    subject: FHIRReference | None = None
    recipient: list[FHIRReference] = Field(default_factory=list)
    payload: list[dict[str, Any]] = Field(default_factory=list)
    meta: FHIRMeta | None = None


class FHIRBundleEntry(BaseModel):
    model_config = ConfigDict(extra="allow")

    fullUrl: str | None = None
    resource: dict[str, Any]


class FHIRBundle(BaseModel):
    """Loose Bundle shape for Phase 1 — entries are dicts so we don't have to discriminate yet.

    Phase 2 may tighten `entry` to a discriminated union over the typed resource models above.
    """

    model_config = ConfigDict(extra="allow")

    resourceType: Literal["Bundle"] = "Bundle"
    type: str = "collection"
    entry: list[FHIRBundleEntry] = Field(default_factory=list)
