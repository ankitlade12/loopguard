# LoopGuard Test Prompts — Patient Scenarios

Paste-ready chat prompts for the LoopGuard Demo Agent in Prompt Opinion. Each scenario exercises a different clinical context, obligation type, and risk level — proving the LLM extractor handles real diversity, not just the canonical lung-nodule case.

> ⚠️ **All patients are SYNTHETIC.** Names and IDs below are deliberately fictitious test data. None correspond to real people. Every FHIR resource carries the `v3-ActReason / HTEST` tag.
>
> 💡 **All prompts are plain English on purpose.** We never name the MCP tool — the LLM-powered LoopGuard Demo Agent picks the right tool from natural language. That's the AI Factor working visibly.
>
> 💡 **Three scenarios have full red→green bundles** so you can demo closure end-to-end:
> - **synthetic-patient-123** (lung nodule) → `open` / `closed` / `partial`
> - **synthetic-patient-456** (hyperkalemia) → `critical_lab_open` / `critical_lab_closed`
> - **synthetic-patient-987** (postpartum HTN) → `postpartum_open` / `postpartum_closed`
>
> Other synthetic patients in this doc only exercise `create_handoff_contract` — `check_loop_status` against an unrelated bundle name will report the loop as still open. That's correct behavior, just not the headline red→green flip.

---

## Quick reference: 5 most demoable scenarios

If you only have time to test 5, do these in order:

1. **#1 Lung Nodule** (pulmonology, abnormal imaging) ← *the canonical demo, full red→green works*
2. **#2 Critical Lab** (potassium, urgent lab review) ← *full red→green, Task-based closure*
3. **#3 Discharge Cardiology** (post-hospitalization follow-up)
4. **#5 Diabetes Endocrinology** (chronic disease specialist referral)
5. **#7 BI-RADS 4 Mammogram** (urgent oncology workup)

The rest (4, 6, 8) showcase additional range. Scenario 6 (postpartum HTN) is also a full red→green flow.

---

## Scenario 1 — Lung Nodule (CANONICAL DEMO PATIENT, full red→green)

**Use this for the actual demo recording.** The closure bundles `open` and `closed` are seeded for this patient.

```
Patient synthetic-patient-123 had a CT chest today showing a suspicious pulmonary nodule. Radiology recommends pulmonology follow-up within 14 days. Track this. Source agent: Radiology Follow-Up Agent. Evidence: DiagnosticReport/ct-chest-001.
```

**Expected extraction:**
- `clinical_trigger.type`: `abnormal_imaging_result`
- `obligation.type`: `specialist_follow_up`
- `obligation.expected_specialty`: `pulmonology`
- `obligation.due_in_days`: `14`
- `escalation.risk_level_if_overdue`: `high`

**Closure flow** (paste each one in turn):
```
It's been 21 days since we logged the lung-nodule case. Has anything actually happened? Check against the open bundle.
```
```
Hand off the lung-nodule case to a care coordinator. High priority.
```
```
The pulmonology appointment got booked and the patient was contacted. Re-check against the closed bundle.
```
```
I need the formal audit record for the lung-nodule contract.
```

---

## Scenario 2 — Critical Lab Value (Hyperkalemia, full red→green)

```
Different patient — synthetic-patient-456 just came back with critical potassium 6.8 mmol/L on a routine BMP. Clinician must review and act within 24 hours. Source: Lab Review Agent. Evidence: Observation/potassium-001.
```

**Expected extraction:**
- `clinical_trigger.type`: `critical_lab_value`
- `obligation.type`: `lab_review`
- `obligation.due_in_days`: `1`
- `obligation.owner`: `primary_care`
- `escalation.risk_level_if_overdue`: `high`
- Closure conditions involve `Task` and `Communication`

**Closure flow:**
```
Two days later — has the critical potassium been reviewed? Check against the critical_lab_open bundle.
```
```
The clinician completed the review and called the patient. Re-check against the critical_lab_closed bundle.
```

**Why interesting:** Different obligation type (lab_review vs. specialist follow-up), much shorter due window (24 hours vs. 14 days), Task-based closure instead of Appointment-based. Proves the closure rules are obligation-type-agnostic.

---

## Scenario 3 — Post-Discharge Cardiology

```
Patient synthetic-patient-789 was discharged today after a STEMI admission. Cardiology recommends follow-up appointment within 7 days. Continue dual antiplatelet therapy. Source: Discharge Planning Agent. Evidence: DiagnosticReport/discharge-summary-789.
```

**Expected extraction:**
- `clinical_trigger.type`: `discharge_recommendation`
- `obligation.type`: `appointment_booking` (or `specialist_follow_up`)
- `obligation.expected_specialty`: `cardiology`
- `obligation.due_in_days`: `7`
- `escalation.risk_level_if_overdue`: `medium` to `high`

**Why interesting:** Most common open-loop scenario in real hospitals. Demonstrates LoopGuard's value beyond imaging follow-up.

---

## Scenario 4 — Patient Communication Required

```
Patient synthetic-patient-321 had her mammogram finalized today but hasn't been notified of the normal results yet. Per policy we need to communicate with her within 5 business days. Source: Mammography Reporting Agent. Evidence: DiagnosticReport/mammo-321-routine.
```

**Expected extraction:**
- `obligation.type`: `patient_communication`
- `obligation.due_in_days`: `5`
- `obligation.owner`: `patient_communication_agent`
- Closure conditions emphasize `Communication` resource

**Why interesting:** Shows LoopGuard handles communication-only obligations (no appointment needed). Different obligation type. Lower urgency.

---

## Scenario 5 — Endocrinology Referral (Chronic Disease)

```
Patient synthetic-patient-654 has new onset type 2 diabetes — HbA1c 9.4. Primary care wants endocrinology referral for management within 30 days, and to start metformin in the meantime. Source: Primary Care Agent. Evidence: Observation/hba1c-654, Observation/fasting-glucose-654.
```

**Expected extraction:**
- `clinical_trigger.type`: `specialist_referral`
- `obligation.type`: `specialist_follow_up`
- `obligation.expected_specialty`: `endocrinology`
- `obligation.due_in_days`: `30`
- Multiple evidence references propagated

**Why interesting:** Multi-evidence trigger, longer due window, chronic disease pattern. Validates that the extractor handles multiple evidence refs correctly.

---

## Scenario 6 — Postpartum Hypertension (full red→green)

```
Patient synthetic-patient-987 just got discharged postpartum with BP at 152 over 96 at the last reading. We need outpatient follow-up within 72 hours for a BP check and reassessment. Source: Postpartum Discharge Agent. Evidence: Observation/bp-postpartum-987.
```

**Expected extraction:**
- `clinical_trigger.type`: `postpartum_follow_up`
- `obligation.type`: `appointment_booking` or `specialist_follow_up`
- `obligation.due_in_days`: `3` (72 hours)
- `escalation.risk_level_if_overdue`: `high` (postpartum hypertension is time-critical)

**Closure flow:**
```
Five days later — has the postpartum BP follow-up happened? Use the postpartum_open bundle.
```
```
The BP appointment was booked and the patient was contacted. Re-check with postpartum_closed.
```

**Why interesting:** Tightest due window so far (3 days). Tests that the LLM correctly parses "72 hours" → 3 days. Postpartum HTN is a real high-mortality open-loop scenario, and the closure path uses Appointment + Communication (not Task) — different shape than the critical-lab closure.

---

## Scenario 7 — BI-RADS 4 Mammography (Urgent Oncology)

```
Patient synthetic-patient-135's mammogram came back BI-RADS 4 in the left breast. We need a breast surgery consult and image-guided biopsy within 10 days. Source: Breast Imaging Agent. Evidence: DiagnosticReport/mammo-135-birads4.
```

**Expected extraction:**
- `clinical_trigger.type`: `abnormal_imaging_result`
- `obligation.type`: `specialist_follow_up`
- `obligation.expected_specialty`: `breast surgery` or `oncology`
- `obligation.due_in_days`: `10`
- `escalation.risk_level_if_overdue`: `high`

**Why interesting:** Shows LoopGuard handles cancer-suspicious workups. Same urgency archetype as the lung nodule but a different specialty + body system. Good for "this also covers oncology workflow safety" message.

---

## Scenario 8 — Specialist Referral with Vague Timing

```
Patient synthetic-patient-246 has persistent abdominal pain with weight loss. Primary care wants a gastroenterology consult, and consider colonoscopy for age-appropriate screening. Source: Primary Care Agent. Evidence: Observation/weight-loss-246.
```

**Expected extraction:**
- `clinical_trigger.type`: `specialist_referral`
- `obligation.expected_specialty`: `gastroenterology`
- `obligation.due_in_days`: extractor will pick a reasonable default — likely `14` or `30`
- `escalation.risk_level_if_overdue`: `medium`

**Why interesting:** Tests how the LLM handles **missing explicit timing**. Real recommendations often don't specify a due window. The extractor must infer a clinically reasonable default. This is a robustness/AI-Factor talking point: regex couldn't do this.

---

## Edge case — recommendation NOT requiring follow-up

The agent should refuse / decline to create a contract for non-actionable input. Try this to see what happens:

```
Patient synthetic-patient-000 had a routine annual physical with no abnormal findings. Counseled on diet and exercise. Source: Wellness Agent.
```

**Expected behavior:** The extractor *might* still create a contract (for "patient education" follow-up) or *might* decline if the recommendation doesn't constitute a trackable obligation. Either response is acceptable; this is a probe for graceful degradation.

---

## Probing the two newer tools (added in the final slice)

After you've created at least one contract for `synthetic-patient-123`:

```
Show me everything still outstanding for synthetic-patient-123.
```

This invokes **`list_open_loops_for_patient`** — the patient-scoped queue. Returns every contract whose latest closure check is not `closed` (or has never been checked).

```
Walk me through everything that's happened with the lung-nodule contract — the full chain of custody.
```

This invokes **`get_contract_history`** — the full audit trail. Returns ordered events: `created` → every `status_checked` → `escalated`. Powers chain-of-custody views.

Both are useful in the demo to show LoopGuard isn't just five-tools-and-done — it's a queryable workflow-safety layer.

---

## Multi-tool flow check (after any of the above)

Once you have a contract_id from any scenario, verify the gap-analysis tool works:

```
What FHIR resources are still missing on that contract at day 15? Use the open bundle.
```

This invokes **`find_missing_closure_events`** — the lighter-weight gap-analysis tool. Returns just `loop_status` + `missing_events` + `risk_level` — no full closure_evidence/risk_reasons payload.

---

## What to look for when reviewing replies

For every successful `create_handoff_contract` call, the agent's reply should include:

| Field | Type | Notes |
|---|---|---|
| `contract_id` | string | starts with `loop-contract-` followed by hex |
| `clinical_trigger.type` | enum | one of the 5 declared types |
| `clinical_trigger.evidence` | array | mirrors what you passed |
| `obligation.expected_specialty` | string \| null | matches medical specialty |
| `obligation.due_in_days` | integer | sane number, ≥ 0 |
| `obligation.owner` | enum | one of 4 owner roles |
| `closure_conditions` | array | at least one rule |
| `escalation.risk_level_if_overdue` | enum | low / medium / high |

If any of these are wrong shape (e.g. `due_in_days: "fourteen"` as a string), that's an extractor bug — paste me the response.

---

## Why this set is a good demo-prep diet

- **Range:** 4 different `obligation.type` values exercised (specialist follow-up, lab review, patient communication, appointment booking)
- **Risk levels:** all 3 (low / medium / high) covered
- **Specialties:** 7+ medical specialties surfaced (pulmonology, cardiology, endocrinology, breast surgery, GI, postpartum, primary care)
- **Due windows:** from 1 day (critical lab) to 30 days (chronic disease)
- **Owner roles:** all 4 covered (`care_coordinator`, `primary_care`, `specialist`, `patient_communication_agent`)
- **Trigger types:** all 5 covered (`abnormal_imaging_result`, `critical_lab_value`, `discharge_recommendation`, `specialist_referral`, `postpartum_follow_up`)
- **Closure shapes:** all 3 (Appointment-based, Task-based, Communication-based) exercised across the three full red→green scenarios
- **All 7 MCP tools:** `create_handoff_contract`, `check_loop_status`, `find_missing_closure_events`, `escalate_open_loop`, `generate_loop_audit_receipt`, `list_open_loops_for_patient`, `get_contract_history`

Run scenarios 1, 2, 6 if you want to demonstrate full-closure breadth (three different closure shapes). Add 3, 5, 7 if you want to demonstrate extraction range. Run all 8 if you want maximum confidence the extractor is robust.
