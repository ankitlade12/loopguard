# LoopGuard Test Prompts — Patient Scenarios

Paste-ready chat prompts for the LoopGuard Demo Agent in Prompt Opinion. Each scenario exercises a different clinical context, obligation type, and risk level — proving the LLM extractor handles real diversity, not just the canonical lung-nodule case.

> ⚠️ **All patients are SYNTHETIC.** Names and IDs below are deliberately fictitious test data. None correspond to real people.
>
> ⚠️ **Closure-check caveat:** the FHIR bundles in `backend/fhir/synthetic_bundles/` are seeded for `synthetic-patient-123` (Maya Thompson). For other synthetic patients, `create_handoff_contract` and `escalate_open_loop` will work cleanly, but `check_loop_status` will report "open" against the demo bundles regardless of patient. The full red→green transition only flows for patient-123. **For demo recording, stick with patient-123.**

---

## Quick reference: 5 most demoable scenarios

If you only have time to test 5, do these in order:

1. **#1 Lung Nodule** (pulmonology, abnormal imaging) ← *the canonical demo, full red→green works*
2. **#2 Critical Lab** (potassium, urgent lab review)
3. **#3 Discharge Cardiology** (post-hospitalization follow-up)
4. **#5 Diabetes Endocrinology** (chronic disease specialist referral)
5. **#7 BI-RADS 4 Mammogram** (urgent oncology workup)

The rest (4, 6, 8) showcase additional range if you have the time.

---

## Scenario 1 — Lung Nodule (CANONICAL DEMO PATIENT)

**Use this for the actual demo recording.** The closure bundles are seeded for this patient.

```
Use the LoopGuard create_handoff_contract tool for synthetic-patient-123. Recommendation: "Suspicious pulmonary nodule on CT chest. Pulmonology follow-up recommended within 14 days." Source agent is "Radiology Follow-Up Agent". Evidence is DiagnosticReport/ct-chest-001.
```

**Expected extraction:**
- `clinical_trigger.type`: `abnormal_imaging_result`
- `obligation.type`: `specialist_follow_up`
- `obligation.expected_specialty`: `pulmonology`
- `obligation.due_in_days`: `14`
- `escalation.risk_level_if_overdue`: `high`

**Closure flow:** Full red→green works. After cue 1, run:
```
Now run check_loop_status. bundle="open" and as_of_days_after_creation=21.
```
```
Escalate this. risk_level "high", route to "Care Coordinator Agent".
```
```
Re-run check_loop_status with bundle="closed".
```
```
Generate the audit receipt.
```

---

## Scenario 2 — Critical Lab Value (Hyperkalemia)

```
Use LoopGuard create_handoff_contract for synthetic-patient-456 (Robert Chen). Recommendation: "Critical potassium 6.8 mmol/L on routine basic metabolic panel. Clinician must review and address within 24 hours." Source agent is "Lab Review Agent". Evidence is Observation/potassium-001.
```

**Expected extraction:**
- `clinical_trigger.type`: `critical_lab_value`
- `obligation.type`: `lab_review`
- `obligation.due_in_days`: `1`
- `obligation.owner`: `primary_care`
- `escalation.risk_level_if_overdue`: `high`
- Closure conditions involve `Task` and `Communication`

**Why interesting:** Different obligation type (lab_review vs. specialist follow-up), much shorter due window (24 hours vs. 14 days), different owner role.

---

## Scenario 3 — Post-Discharge Cardiology

```
Use LoopGuard create_handoff_contract for synthetic-patient-789 (Linda Martinez). Recommendation: "Patient discharged today after STEMI admission. Cardiology follow-up appointment recommended within 7 days. Continue dual antiplatelet therapy." Source agent is "Discharge Planning Agent". Evidence is DiagnosticReport/discharge-summary-789.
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
Use LoopGuard create_handoff_contract for synthetic-patient-321 (David Wright). Recommendation: "Mammography report finalized but patient has not yet been notified of normal results. Patient communication required within 5 business days per institutional policy." Source agent is "Mammography Reporting Agent". Evidence is DiagnosticReport/mammo-321-routine.
```

**Expected extraction:**
- `clinical_trigger.type`: `abnormal_imaging_result` or `discharge_recommendation`
- `obligation.type`: `patient_communication`
- `obligation.due_in_days`: `5`
- `obligation.owner`: `patient_communication_agent`
- Closure conditions emphasize `Communication` resource

**Why interesting:** Shows LoopGuard handles communication-only obligations (no appointment needed). Different obligation type. Lower urgency.

---

## Scenario 5 — Endocrinology Referral (Chronic Disease)

```
Use LoopGuard create_handoff_contract for synthetic-patient-654 (Aisha Williams). Recommendation: "New onset type 2 diabetes mellitus, HbA1c 9.4. Endocrinology referral for management within 30 days. Initiate metformin in interim." Source agent is "Primary Care Agent". Evidence is Observation/hba1c-654, Observation/fasting-glucose-654.
```

**Expected extraction:**
- `clinical_trigger.type`: `specialist_referral`
- `obligation.type`: `specialist_follow_up`
- `obligation.expected_specialty`: `endocrinology`
- `obligation.due_in_days`: `30`
- Multiple evidence references propagated

**Why interesting:** Multi-evidence trigger, longer due window, chronic disease pattern. Validates that the extractor handles multiple evidence refs correctly.

---

## Scenario 6 — Postpartum Hypertension

```
Use LoopGuard create_handoff_contract for synthetic-patient-987 (Maria Garcia). Recommendation: "Postpartum patient discharged home with elevated blood pressure (152/96) at last reading. Outpatient follow-up within 72 hours for blood pressure check and reassessment." Source agent is "Postpartum Discharge Agent". Evidence is Observation/bp-postpartum-987.
```

**Expected extraction:**
- `clinical_trigger.type`: `postpartum_follow_up`
- `obligation.type`: `appointment_booking` or `specialist_follow_up`
- `obligation.due_in_days`: `3` (72 hours)
- `escalation.risk_level_if_overdue`: `high` (postpartum hypertension is time-critical)

**Why interesting:** Tightest due window so far (3 days). Tests that the LLM correctly parses "72 hours" → 3 days. Postpartum HTN is a real high-mortality open-loop scenario.

---

## Scenario 7 — BI-RADS 4 Mammography (Urgent Oncology)

```
Use LoopGuard create_handoff_contract for synthetic-patient-135 (Jennifer Park). Recommendation: "Mammography reveals BI-RADS 4 finding in left breast. Breast surgery consultation and image-guided biopsy recommended within 10 days." Source agent is "Breast Imaging Agent". Evidence is DiagnosticReport/mammo-135-birads4.
```

**Expected extraction:**
- `clinical_trigger.type`: `abnormal_imaging_result`
- `obligation.type`: `specialist_follow_up`
- `obligation.expected_specialty`: `breast surgery` or `oncology`
- `obligation.due_in_days`: `10`
- `escalation.risk_level_if_overdue`: `high`

**Why interesting:** Shows LoopGuard handles cancer-suspicious workups. Less common than lung-nodule but same urgency archetype. Good for "this also covers oncology workflow safety" message.

---

## Scenario 8 — Specialist Referral with Vague Timing

```
Use LoopGuard create_handoff_contract for synthetic-patient-246 (Carlos Rodriguez). Recommendation: "Persistent abdominal pain with weight loss. Gastroenterology consultation recommended; consider colonoscopy for age-appropriate screening." Source agent is "Primary Care Agent". Evidence is Observation/weight-loss-246.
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
Use LoopGuard create_handoff_contract for synthetic-patient-000. Recommendation: "Routine annual physical, no abnormal findings. Patient educated about diet and exercise." Source agent is "Wellness Agent".
```

**Expected behavior:** The extractor *might* still create a contract (for "patient education" follow-up) or *might* decline if the recommendation doesn't constitute a trackable obligation. Either response is acceptable; this is a probe for graceful degradation.

---

## Multi-tool flow check (after any of the above)

Once you have a contract_id from any scenario, verify the other tools work:

```
Use find_missing_closure_events on contract <CONTRACT_ID> with bundle="open" and as_of_days_after_creation=15.
```

This is the lighter-weight gap-analysis tool. Returns just `loop_status` + `missing_events` + `risk_level` — no full closure_evidence/risk_reasons payload.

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

- **Range:** 4 different `obligation.type` values exercised
- **Risk levels:** all 3 (low / medium / high) covered
- **Specialties:** 7+ medical specialties surfaced (pulmonology, cardiology, endocrinology, breast surgery, GI, postpartum, primary care)
- **Due windows:** from 1 day (critical lab) to 30 days (chronic disease)
- **Owner roles:** all 4 covered (`care_coordinator`, `primary_care`, `specialist`, `patient_communication_agent`)
- **Trigger types:** all 5 covered (`abnormal_imaging_result`, `critical_lab_value`, `discharge_recommendation`, `specialist_referral`, `postpartum_follow_up`)

Run scenarios 1, 2, 3, 5, 7 if you want to demonstrate range to judges. Run all 8 if you want maximum confidence the extractor is robust.
