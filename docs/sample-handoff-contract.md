# Sample Handoff Contract — Annotated Walk-Through

This is the canonical "Suspicious Lung Nodule Follow-Up" scenario from `LoopGuard_Project_Idea.md`, traced end-to-end through the actual Phase 2 system. Use it to brief judges, verify the demo, or sanity-check that a code change still produces the same primitives.

---

## 1. The recommendation (what the LLM sees)

Source agent: **Radiology Follow-Up Agent**
Patient: `synthetic-patient-123` (Maya Thompson, age 58, ED visit for persistent cough)
Evidence: `DiagnosticReport/ct-chest-001`

Free-text recommendation, exactly as ingested:

> Suspicious pulmonary nodule on CT chest. Pulmonology follow-up recommended within 14 days.

This is the only thing LoopGuard receives. There is no schema, no structured payload — just the natural-language conclusion the radiology agent generated.

---

## 2. The extracted obligation (what the LLM returns)

LoopGuard's obligation extractor calls Claude with the system prompt in [`backend/contracts/prompts/obligation_extraction.py`](../backend/contracts/prompts/obligation_extraction.py) and uses the Anthropic SDK's `messages.parse()` to validate the response against the Pydantic [`ExtractedObligation`](../backend/contracts/extractor_schema.py) schema. Output:

```json
{
  "clinical_trigger_type": "abnormal_imaging_result",
  "clinical_trigger_description": "Suspicious pulmonary nodule on CT chest",
  "obligation_type": "specialist_follow_up",
  "obligation_description": "Book pulmonology appointment",
  "expected_fhir_resource": "Appointment",
  "expected_specialty": "pulmonology",
  "due_in_days": 14,
  "owner_role": "care_coordinator",
  "closure_conditions": [
    {
      "resource": "Appointment",
      "criteria": "Appointment specialty equals pulmonology and status is booked"
    },
    {
      "resource": "Communication",
      "criteria": "Patient contacted about follow-up plan"
    }
  ],
  "escalation_risk_level": "high",
  "escalation_route_to": "Care Coordinator Agent",
  "escalation_message": "Pulmonology follow-up has not been scheduled within expected window."
}
```

**Why this is the AI Factor.** A regex can't decide that "follow-up recommended within 14 days" implies a `specialist_follow_up` obligation owned by a `care_coordinator` with closure conditions covering both an `Appointment` and a `Communication`. The LLM does the categorical mapping; deterministic code stamps the contract_id and timestamp.

---

## 3. The full HandoffContract (after the builder)

`to_handoff_contract()` adds the contract metadata. The resulting `HandoffContract` is what `POST /api/contracts` returns:

```json
{
  "contract_id": "loop-contract-a1b2c3",
  "patient_id": "synthetic-patient-123",
  "created_by_agent": "Radiology Follow-Up Agent",
  "created_at": "2026-04-13T10:15:00Z",
  "clinical_trigger": {
    "type": "abnormal_imaging_result",
    "description": "Suspicious pulmonary nodule on CT chest",
    "evidence": ["DiagnosticReport/ct-chest-001"]
  },
  "obligation": {
    "type": "specialist_follow_up",
    "description": "Book pulmonology appointment",
    "expected_fhir_resource": "Appointment",
    "expected_specialty": "pulmonology",
    "due_in_days": 14,
    "owner": "care_coordinator"
  },
  "closure_conditions": [
    {"resource": "Appointment", "criteria": "Appointment specialty equals pulmonology and status is booked"},
    {"resource": "Communication", "criteria": "Patient contacted about follow-up plan"}
  ],
  "escalation": {
    "risk_level_if_overdue": "high",
    "route_to": "Care Coordinator Agent",
    "message": "Pulmonology follow-up has not been scheduled within expected window."
  }
}
```

`contract_id` is generated as `loop-contract-<6-hex>` from `uuid4()`. The exact value differs per run.

---

## 4. The matching FHIR resources (what the deterministic checker reads)

Two synthetic bundles ship under `backend/fhir/synthetic_bundles/`. The closure checker resolves each `closure_condition` against the bundle.

### Open-loop bundle (`open_loop_bundle.json` — 4 resources)

- `Patient/synthetic-patient-123`
- `Encounter/ed-visit-001`
- `DiagnosticReport/ct-chest-001`
- `ServiceRequest/pulmonology-referral-001`

No `Appointment`, no `Communication`. Both closure conditions fail.

### Closed-loop bundle (`closed_loop_bundle.json` — 7 resources)

Same 4 resources plus:

- `Appointment/pulm-appointment-001` — `status: "booked"`, `specialty: [{"text": "pulmonology"}]`
- `Task/follow-up-task-001` — `status: "completed"`
- `Communication/patient-message-001` — `status: "completed"`, recipient is the patient

Both closure conditions match.

### Partially-closed bundle (`partially_closed_bundle.json` — 5 resources)

The 4 open-loop resources plus the `Appointment`. No `Communication`, no `Task`. The first condition matches, the second doesn't — the loop is `open_pending` if within window, `open_risk` if overdue.

Every resource carries the FHIR test-data tag (`v3-ActReason` code `HTEST`) so that no synthetic value can ever be mistaken for real PHI.

---

## 5. The closure check at 21 days against the open-loop bundle

`GET /api/contracts/{id}/status?bundle=open&as_of_days_after_creation=21` runs the deterministic checker. The contract's `due_in_days` is 14, so 21 days open means overdue by 7. Output:

```json
{
  "loop_status": "open_risk",
  "days_open": 21,
  "missing_events": [
    "No Appointment found with specialty 'pulmonology' and a booked status.",
    "No completed patient Communication found."
  ],
  "closure_evidence": [],
  "risk_level": "high",
  "risk_reasons": [
    "Follow-up overdue by 7 days (due in 14, open 21).",
    "No Appointment found with specialty 'pulmonology' and a booked status.",
    "No completed patient Communication found.",
    "Triggering event is abnormal imaging result."
  ],
  "checked_at": "2026-05-04T10:15:00Z"
}
```

`risk_level=high` follows from the transparent rule table in [`checker.py`](../backend/contracts/checker.py): overdue + no Appointment + abnormal imaging trigger.

---

## 6. The audit receipt after escalation

After `POST /api/contracts/{id}/escalate` and another status check, `GET /api/contracts/{id}/audit-receipt` returns the defensible record:

```json
{
  "contract_id": "loop-contract-a1b2c3",
  "source_agent": "Radiology Follow-Up Agent",
  "trigger_evidence": ["DiagnosticReport/ct-chest-001"],
  "expected_closure": "Appointment (pulmonology) within 14 days",
  "actual_closure": null,
  "status": "open_risk",
  "escalated": true,
  "checked_at": "2026-05-04T10:15:00Z"
}
```

After re-running the status check against the **closed-loop bundle**, the same audit-receipt endpoint returns:

```json
{
  "contract_id": "loop-contract-a1b2c3",
  "source_agent": "Radiology Follow-Up Agent",
  "trigger_evidence": ["DiagnosticReport/ct-chest-001"],
  "expected_closure": "Appointment (pulmonology) within 14 days",
  "actual_closure": "Appointment/pulm-appointment-001",
  "status": "closed",
  "escalated": true,
  "checked_at": "2026-05-04T10:15:05Z"
}
```

`escalated` stays `true` even after the loop closes — the receipt is append-only.

---

## 7. Why this is the demo's strongest moment

1. The radiology agent produced a recommendation in plain English.
2. LoopGuard's LLM extractor turned that into a structured, FHIR-grounded obligation **with no human in the loop**.
3. The deterministic checker found the gap (no Appointment, no Communication) and produced an explainable risk score.
4. The escalation routed to the Care Coordinator Agent.
5. After the synthetic Scheduler + Patient Communication agents acted, the same checker re-evaluated and the loop closed.
6. Every step is captured in an Audit Receipt.

The dashboard's red-to-green flip is just a visualization of step 5. The audit receipt is what makes it defensible — judges can see exactly what was recommended, what was checked, what was missing, and what closed it.

---

## 8. Reproducing this end-to-end

```bash
# Backend
make dev   # http://localhost:8000

# In another shell
curl -X POST http://localhost:8000/api/contracts \
  -H 'content-type: application/json' \
  -d '{
    "patient_id": "synthetic-patient-123",
    "source_agent": "Radiology Follow-Up Agent",
    "recommendation": "Suspicious pulmonary nodule on CT chest. Pulmonology follow-up recommended within 14 days.",
    "evidence_refs": ["DiagnosticReport/ct-chest-001"]
  }'
# → captures the auto-generated contract_id from the response

curl "http://localhost:8000/api/contracts/$CONTRACT_ID/status?bundle=open&as_of_days_after_creation=21"
# → loop_status: "open_risk"

curl -X POST http://localhost:8000/api/contracts/$CONTRACT_ID/escalate \
  -H 'content-type: application/json' \
  -d '{"risk_level": "high", "route_to": "Care Coordinator Agent"}'
# → escalation_status: "sent"

curl "http://localhost:8000/api/contracts/$CONTRACT_ID/status?bundle=closed"
# → loop_status: "closed"

curl "http://localhost:8000/api/contracts/$CONTRACT_ID/audit-receipt"
# → final receipt with actual_closure populated
```

`scripts/load_fhir_bundle.py open` automates the first POST step.
