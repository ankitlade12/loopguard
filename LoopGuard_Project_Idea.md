# LoopGuard — Closing the Loop Between Healthcare Agents

## One-Line Pitch

**LoopGuard is an A2A/MCP healthcare agent that turns every AI-generated clinical recommendation into a trackable obligation, monitors FHIR resources to verify whether the loop actually closed, and escalates when a patient is at risk of falling through the cracks.**

---

## Tagline

> **Healthcare agents should not just make recommendations. They should make sure someone owns the next step.**

---

## Problem

Healthcare workflows fail not only because clinicians lack information, but because recommended next steps silently disappear.

A radiology report may recommend a follow-up CT.  
A discharge summary may recommend a cardiology appointment.  
A lab result may require urgent review.  
A specialist referral may be placed but never scheduled.  
A care coordinator may assume someone else contacted the patient.

In traditional healthcare systems, these failures are called **open loops**.

In a future healthcare AI ecosystem, the risk becomes even worse:

- One agent generates a recommendation.
- Another agent summarizes the case.
- A third agent creates patient instructions.
- A fourth agent schedules follow-up.
- But no system verifies whether the downstream action actually happened.

This creates a dangerous gap:

> **AI agents can create clinical obligations without ensuring they are completed.**

LoopGuard solves this gap.

---

## Why This Idea Is Novel

Most healthcare AI hackathon teams will build agents that generate outputs:

- clinical summaries
- prior authorization drafts
- patient education
- discharge instructions
- referral recommendations
- symptom triage
- specialist chatbots

LoopGuard is different.

It does not simply generate another recommendation. It asks:

> **After an agent makes a recommendation, did the healthcare system actually close the loop?**

That makes LoopGuard a workflow-safety layer for multi-agent healthcare systems.

---

## Why This Is Less Crowded

This idea is less obvious than prior authorization, medical summarization, or clinical chatbot workflows.

Most teams will likely focus on flashy AI output generation. LoopGuard focuses on the overlooked operational failure that happens after the output is created.

That makes it:

- more niche
- more infrastructure-native
- more directly aligned with A2A
- more defensible as a marketplace primitive
- more useful across multiple healthcare workflows

---

## Core Concept

LoopGuard turns agent recommendations into **Handoff Contracts**.

A Handoff Contract defines:

- what was recommended
- which agent created the recommendation
- what evidence triggered it
- what downstream event must happen
- when it must happen
- who owns the next step
- what FHIR resources prove closure
- what escalation should happen if closure is missing

LoopGuard then monitors synthetic FHIR data to determine whether the expected event occurred.

---

## Example Scenario

### Clinical Story

A synthetic patient receives a chest CT.

The radiology report says:

> “Suspicious pulmonary nodule. Pulmonology follow-up recommended within 14 days.”

A Radiology Follow-Up Agent creates a recommendation.

LoopGuard converts that recommendation into a Handoff Contract.

Twenty-one days later, LoopGuard checks the patient record.

It finds:

- DiagnosticReport exists
- ServiceRequest exists
- No Appointment exists
- No completed Task exists
- No Communication to the patient exists

LoopGuard escalates the case.

---

## Example Output

```json
{
  "loop_status": "open_risk",
  "trigger": "Suspicious pulmonary nodule on CT",
  "expected_closure": "Pulmonology appointment booked within 14 days",
  "days_open": 21,
  "missing_events": [
    "No Appointment found",
    "No completed Task found",
    "No patient Communication found"
  ],
  "risk_level": "high",
  "recommended_action": "Escalate to care coordinator"
}
```

---

## Product Name Options

Recommended name:

# **LoopGuard**

Alternative names:

1. **CareLoop Sentinel**
2. **ClosureWatch**
3. **Handoff Sentinel**
4. **OpenLoop AI**
5. **Clinical Loop Monitor**
6. **ObligationGraph**
7. **CareTrace**

---

## Final Product Positioning

**LoopGuard is the missing accountability layer for healthcare agent ecosystems.**

It ensures that AI-generated recommendations do not remain passive text. Instead, every recommendation becomes a trackable obligation with a due date, owner, evidence trail, and closure condition.

---

## What LoopGuard Does

LoopGuard performs five core functions:

1. **Extracts obligations** from agent outputs.
2. **Creates handoff contracts** with expected closure conditions.
3. **Monitors FHIR resources** for evidence of closure.
4. **Detects open loops** when expected actions are missing or overdue.
5. **Escalates unresolved obligations** to the appropriate human or downstream agent.

---

## Why This Fits the Hackathon

The hackathon rewards projects that show healthcare agents collaborating through MCP, A2A, and FHIR context.

LoopGuard fits this perfectly because it is not just a standalone agent. It is a coordination layer that other agents can call.

It can be published as:

- an MCP Superpower
- an A2A Agent
- a reusable marketplace component

Any healthcare agent that creates a recommendation can register that recommendation with LoopGuard.

---

## Key Hackathon Differentiator

Most agents answer the question:

> “What should happen next?”

LoopGuard answers the more important question:

> **“Did what should happen next actually happen?”**

That is the winning distinction.

---

## Core Users

### 1. Care Coordinators

They need to know which patients have unresolved follow-ups.

### 2. Primary Care Teams

They need visibility into referrals, abnormal results, and missed follow-up tasks.

### 3. Specialists

They need to know whether referred patients actually reached the right clinic.

### 4. Hospital Discharge Teams

They need to make sure post-discharge appointments, home health services, equipment, and medication tasks are completed.

### 5. Health System Operations Teams

They need a scalable way to monitor workflow failures across patients and departments.

---

## Primary Use Cases

### Use Case 1: Abnormal Imaging Follow-Up

A CT scan shows a suspicious finding. A follow-up referral is recommended. LoopGuard checks whether the referral resulted in an appointment.

### Use Case 2: Critical Lab Follow-Up

A critical lab result returns after the patient leaves. LoopGuard checks whether a clinician reviewed it and created a task.

### Use Case 3: Discharge Follow-Up

A patient is discharged with instructions to see cardiology in 7 days. LoopGuard checks whether an appointment was booked.

### Use Case 4: Specialist Referral Closure

A PCP refers a patient to endocrinology. LoopGuard verifies whether the referral was scheduled, completed, or still pending.

### Use Case 5: Postpartum Follow-Up

A postpartum patient has elevated blood pressure. LoopGuard checks whether follow-up contact or an appointment was completed.

---

## MVP Scope

For the hackathon, focus on one clear, visceral scenario:

# **Suspicious Lung Nodule Follow-Up**

This scenario is ideal because:

- the clinical risk is easy to understand
- the workflow is concrete
- FHIR mapping is clean
- the demo is emotionally strong
- it avoids becoming a diagnosis engine
- it demonstrates real care coordination value

---

## Synthetic Patient Demo

### Patient

```json
{
  "patient_id": "synthetic-patient-123",
  "name": "Maya Thompson",
  "age": 58,
  "encounter": "Emergency Department visit for persistent cough"
}
```

### Triggering Event

```json
{
  "resourceType": "DiagnosticReport",
  "id": "ct-chest-001",
  "status": "final",
  "code": {
    "text": "CT Chest"
  },
  "conclusion": "Suspicious pulmonary nodule. Pulmonology follow-up recommended within 14 days."
}
```

### Initial Recommendation

```json
{
  "resourceType": "ServiceRequest",
  "id": "pulmonology-referral-001",
  "status": "active",
  "intent": "order",
  "code": {
    "text": "Pulmonology referral"
  },
  "reasonReference": [
    {
      "reference": "DiagnosticReport/ct-chest-001"
    }
  ]
}
```

### Missing Closure Resources

LoopGuard searches for:

- `Appointment`
- `Task`
- `Communication`
- `Encounter`

It finds none.

---

## Handoff Contract Schema

```json
{
  "contract_id": "loop-contract-001",
  "patient_id": "synthetic-patient-123",
  "created_by_agent": "Radiology Follow-Up Agent",
  "created_at": "2026-05-04T10:15:00Z",
  "clinical_trigger": {
    "type": "abnormal_imaging_result",
    "description": "Suspicious pulmonary nodule on CT chest",
    "evidence": [
      "DiagnosticReport/ct-chest-001"
    ]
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
    {
      "resource": "Appointment",
      "criteria": "Appointment specialty equals pulmonology and status is booked"
    },
    {
      "resource": "Communication",
      "criteria": "Patient contacted about follow-up plan"
    }
  ],
  "escalation": {
    "risk_level_if_overdue": "high",
    "route_to": "Care Coordinator Agent",
    "message": "Pulmonology follow-up has not been scheduled within expected window."
  }
}
```

---

## MCP Superpower Design

### MCP Server Name

```text
loopguard-mcp
```

### MCP Tools

#### 1. `create_handoff_contract`

Creates a trackable obligation from another agent's recommendation.

Input:

```json
{
  "patient_id": "synthetic-patient-123",
  "source_agent": "Radiology Follow-Up Agent",
  "recommendation": "Pulmonology follow-up recommended within 14 days",
  "evidence_refs": ["DiagnosticReport/ct-chest-001"]
}
```

Output:

```json
{
  "contract_id": "loop-contract-001",
  "status": "created",
  "expected_closure": "Pulmonology appointment booked within 14 days"
}
```

---

#### 2. `check_loop_status`

Checks whether the expected downstream action happened.

Input:

```json
{
  "contract_id": "loop-contract-001",
  "patient_id": "synthetic-patient-123"
}
```

Output:

```json
{
  "loop_status": "open_risk",
  "days_open": 21,
  "missing_events": [
    "No Appointment found",
    "No patient Communication found"
  ],
  "risk_level": "high"
}
```

---

#### 3. `find_missing_closure_events`

Returns the exact missing FHIR events needed to close the loop.

Input:

```json
{
  "patient_id": "synthetic-patient-123",
  "contract_id": "loop-contract-001"
}
```

Output:

```json
{
  "missing_fhir_resources": [
    "Appointment",
    "Communication",
    "Task"
  ],
  "recommended_next_action": "Create urgent care coordinator task"
}
```

---

#### 4. `escalate_open_loop`

Routes the unresolved loop to the right downstream agent or human role.

Input:

```json
{
  "contract_id": "loop-contract-001",
  "risk_level": "high",
  "route_to": "Care Coordinator Agent"
}
```

Output:

```json
{
  "escalation_status": "sent",
  "assigned_to": "Care Coordinator Agent",
  "message": "Pulmonology follow-up overdue by 7 days."
}
```

---

#### 5. `generate_loop_audit_receipt`

Creates a final audit receipt showing what was recommended, what was checked, and what is still missing.

Input:

```json
{
  "contract_id": "loop-contract-001"
}
```

Output:

```json
{
  "audit_receipt": {
    "contract_id": "loop-contract-001",
    "source_agent": "Radiology Follow-Up Agent",
    "trigger_evidence": ["DiagnosticReport/ct-chest-001"],
    "expected_closure": "Appointment/pulmonology",
    "actual_closure": null,
    "status": "open_risk",
    "escalated": true
  }
}
```

---

## A2A Agent Design

### Agent Name

```text
LoopGuard Agent
```

### Agent Role

The LoopGuard Agent receives recommendations from other agents, converts them into obligations, monitors closure, and escalates unresolved loops.

### Agent Collaborators

1. **Radiology Follow-Up Agent**
   - detects abnormal imaging follow-up recommendations

2. **LoopGuard Agent**
   - creates and monitors handoff contracts

3. **Scheduler Agent**
   - checks appointment status

4. **Care Coordinator Agent**
   - receives escalation and creates follow-up task

5. **Patient Communication Agent**
   - drafts patient outreach message

---

## A2A Workflow

### Step 1: Radiology Agent Detects Recommendation

Radiology Follow-Up Agent:

> “This CT report recommends pulmonology follow-up within 14 days.”

### Step 2: Radiology Agent Calls LoopGuard

LoopGuard creates a Handoff Contract.

### Step 3: Scheduler Agent Checks Appointment

Scheduler Agent reports:

> “No pulmonology appointment exists.”

### Step 4: LoopGuard Determines Risk

LoopGuard calculates:

- due date passed
- no appointment
- no communication
- no task
- high-risk abnormal imaging finding

### Step 5: Care Coordinator Agent Gets Escalation

Care Coordinator Agent receives:

> “Patient has unresolved pulmonology follow-up after suspicious CT finding. Please contact patient and schedule appointment.”

### Step 6: LoopGuard Creates Audit Receipt

LoopGuard records:

- source recommendation
- evidence
- missing closure events
- escalation action

---

## FHIR Resources Used

LoopGuard should use canonical FHIR resources:

| FHIR Resource | Purpose |
|---|---|
| `Patient` | identifies synthetic patient |
| `Encounter` | visit context |
| `DiagnosticReport` | abnormal imaging/lab result |
| `Observation` | structured clinical findings |
| `ServiceRequest` | referral/order created |
| `Appointment` | evidence that follow-up was scheduled |
| `Task` | evidence that someone owns the next action |
| `Communication` | evidence that patient was contacted |
| `Provenance` | tracks which agent created the recommendation |
| `AuditEvent` | records access/check/escalation events |

---

## Risk Scoring Logic

LoopGuard does not need a complex black-box model for MVP.

Use transparent rules plus LLM-based obligation extraction.

### Risk Factors

| Signal | Risk Contribution |
|---|---|
| Abnormal imaging finding | High |
| Critical lab value | High |
| Follow-up overdue | High |
| No assigned task | Medium |
| No patient communication | Medium |
| No appointment | High |
| High-risk condition | Medium |
| Multiple failed contact attempts | Medium |

### Example Risk Output

```json
{
  "risk_level": "high",
  "risk_reasons": [
    "Follow-up overdue by 7 days",
    "No Appointment resource found",
    "No Communication resource found",
    "Triggering event is abnormal imaging finding"
  ]
}
```

---

## What AI Actually Does

LoopGuard should not be framed as a basic rule engine.

The AI layer performs:

1. **Obligation extraction**
   - Converts natural language recommendations into structured follow-up obligations.

2. **Closure-condition generation**
   - Determines what FHIR resources would prove completion.

3. **Workflow interpretation**
   - Understands whether the recommendation implies scheduling, review, communication, medication action, or specialist referral.

4. **Escalation message generation**
   - Creates clear, role-specific messages for care coordinators or downstream agents.

5. **Multi-agent coordination**
   - Orchestrates between radiology, scheduler, care coordinator, and patient communication agents.

---

## What Should Stay Rule-Based

Keep these deterministic for trust:

- date calculations
- overdue status
- resource existence checks
- risk thresholding
- escalation routing
- audit receipt generation

This makes the system explainable and safe.

---

## Demo Script: 3 Minutes

### 0:00–0:20 — Hook

Show the problem:

> “AI agents can recommend follow-up, but patients still fall through the cracks if no one verifies the next step happened.”

### 0:20–0:50 — Patient Scenario

Show synthetic patient Maya Thompson.

Display:

- CT chest result
- suspicious pulmonary nodule
- pulmonology follow-up recommended within 14 days

### 0:50–1:20 — Agent Recommendation

Radiology Follow-Up Agent says:

> “Pulmonology follow-up should be scheduled within 14 days.”

LoopGuard converts this to a Handoff Contract.

Show:

```json
{
  "expected_closure": "Pulmonology appointment booked",
  "due_in_days": 14,
  "owner": "care_coordinator"
}
```

### 1:20–1:55 — Loop Check

LoopGuard searches FHIR context.

Show check results:

- DiagnosticReport found
- ServiceRequest found
- Appointment missing
- Task missing
- Communication missing

### 1:55–2:25 — Escalation

LoopGuard flags:

```json
{
  "loop_status": "open_risk",
  "days_open": 21,
  "risk_level": "high"
}
```

Care Coordinator Agent receives escalation.

### 2:25–2:50 — Closure

Scheduler Agent creates appointment.

Patient Communication Agent drafts outreach.

LoopGuard re-checks and marks:

```json
{
  "loop_status": "closed",
  "closure_evidence": [
    "Appointment/pulm-appointment-001",
    "Communication/patient-message-001"
  ]
}
```

### 2:50–3:00 — Final Punchline

End with:

> “LoopGuard turns healthcare AI recommendations into accountable, closed-loop care.”

---

## UI Demo Layout

Create a simple dashboard with four panels:

### Panel 1: Patient Timeline

Shows:

- ED visit
- CT result
- referral recommendation
- overdue date

### Panel 2: Handoff Contract

Shows:

- source agent
- recommendation
- expected closure
- due date
- owner

### Panel 3: Loop Status

Shows:

- green: closed
- yellow: pending
- red: overdue/open risk

### Panel 4: Escalation

Shows:

- assigned care coordinator
- drafted message
- audit receipt

---

## Visual Moment for Judges

The best moment in the demo should be:

> A red “Open Risk” card appears because a suspicious CT follow-up is overdue and no appointment exists.

Then after the Scheduler Agent acts:

> The card turns green: “Loop Closed.”

This is more compelling than only showing JSON.

---

## Marketplace Story

LoopGuard can be used by any healthcare agent that creates downstream obligations.

Examples:

- prior authorization agents
- discharge agents
- radiology agents
- lab review agents
- referral agents
- chronic care agents
- postpartum monitoring agents
- pediatric follow-up agents

Marketplace value:

> **Other healthcare agents can call LoopGuard to make their recommendations accountable.**

This makes it more reusable than a single-purpose clinical agent.

---

## Judging Criteria Alignment

### AI Factor

LoopGuard uses AI to extract obligations from clinical recommendations, interpret what closure means, and coordinate multiple agents. This is beyond a simple rule-based checklist because the system must understand natural-language clinical intent and map it to structured FHIR closure conditions.

### Potential Impact

Open clinical loops create delayed diagnoses, missed follow-ups, readmissions, and preventable harm. LoopGuard targets a real operational failure that affects hospitals, clinics, and patients.

### Feasibility

The MVP is feasible because it can use synthetic FHIR resources and a small number of deterministic checks. The system does not need real patient data or live hospital integration for the hackathon demo.

---

## Why This Is Better Than a Generic Clinical Agent

Generic clinical agents produce recommendations.

LoopGuard makes recommendations accountable.

Generic agents answer questions.

LoopGuard monitors whether action happened.

Generic agents summarize FHIR data.

LoopGuard turns FHIR events into workflow closure proof.

---

## Why This Is Better Than Prior Authorization

Prior authorization is high impact, but crowded. Many teams will likely build agents that draft prior authorization submissions.

LoopGuard is less crowded because it targets care coordination failure, not paperwork automation.

It also has a broader marketplace story because it can monitor obligations created by many types of agents, including prior authorization agents.

---

## Why This Is Better Than Pure ProofHandoff

ProofHandoff focuses on verifying claims against evidence.

That is valuable, but clinical claims can be hard to verify because many safety issues are not direct contradictions. They are omissions, missing actions, or unresolved responsibilities.

LoopGuard is cleaner because it checks concrete closure events:

- Was the appointment booked?
- Was the lab reviewed?
- Was the patient contacted?
- Was a task assigned?
- Was the referral completed?

This is easier to demo and harder to dismiss.

---

## Technical Architecture

### Layer 1: Agent Input

Receives recommendation text from another agent.

### Layer 2: Obligation Extractor

Uses LLM reasoning to extract:

- action type
- due date
- patient
- owner
- evidence
- closure condition

### Layer 3: Handoff Contract Store

Stores structured contracts.

### Layer 4: FHIR Context Reader

Reads synthetic FHIR resources from Prompt Opinion context.

### Layer 5: Closure Checker

Checks if the expected FHIR event exists.

### Layer 6: Escalation Router

Routes unresolved loops to downstream agents/humans.

### Layer 7: Audit Receipt Generator

Creates a clear record of:

- recommendation
- evidence
- checks performed
- missing events
- escalation

---

## Suggested Repo Structure

```text
loopguard/
├── README.md
├── app/
│   ├── main.py
│   ├── agents/
│   │   ├── loopguard_agent.py
│   │   ├── radiology_followup_agent.py
│   │   ├── scheduler_agent.py
│   │   └── care_coordinator_agent.py
│   ├── mcp/
│   │   ├── server.py
│   │   └── tools.py
│   ├── fhir/
│   │   ├── client.py
│   │   ├── resources.py
│   │   └── synthetic_bundle.json
│   ├── contracts/
│   │   ├── schema.py
│   │   └── store.py
│   └── ui/
│       └── dashboard.py
├── docs/
│   ├── architecture.md
│   ├── demo-script.md
│   └── sample-handoff-contract.md
└── tests/
    ├── test_loop_status.py
    ├── test_contract_creation.py
    └── test_escalation.py
```

---

## MVP Implementation Plan

### Step 1: Create Synthetic FHIR Bundle

Include:

- Patient
- Encounter
- DiagnosticReport
- Observation
- ServiceRequest
- optional Appointment
- optional Task
- optional Communication

Create two versions:

1. Open-loop bundle: no appointment exists.
2. Closed-loop bundle: appointment and communication exist.

### Step 2: Build Handoff Contract Schema

Define a simple Pydantic model or JSON schema.

### Step 3: Build MCP Tools

Implement:

- create handoff contract
- check loop status
- escalate open loop
- generate audit receipt

### Step 4: Build A2A Flow

Simulate:

- Radiology Agent creates recommendation
- LoopGuard creates contract
- Scheduler Agent checks status
- Care Coordinator Agent receives escalation

### Step 5: Build Demo Dashboard

Use a simple web UI to show:

- patient timeline
- handoff contract
- loop status
- escalation receipt

### Step 6: Record Demo Video

Focus on the red-to-green loop closure moment.

---

## Sample README Opening

```markdown
# LoopGuard

LoopGuard is an A2A/MCP healthcare agent that prevents AI-generated clinical recommendations from falling through the cracks.

When a healthcare agent recommends follow-up, LoopGuard converts that recommendation into a trackable handoff contract, monitors FHIR resources for evidence of completion, and escalates when the loop remains open.

The demo shows a synthetic patient with a suspicious lung nodule. A radiology agent recommends pulmonology follow-up within 14 days, but no appointment is scheduled. LoopGuard detects the open loop, escalates to a care coordinator, and marks the loop closed once follow-up is booked.
```

---

## What to Say in the Submission

Use this exact framing:

> **LoopGuard solves the problem that appears after healthcare agents generate recommendations: accountability. It turns recommendations into FHIR-grounded handoff contracts and verifies whether the expected downstream action actually happened.**

---

## Final Recommendation

Build **LoopGuard**.

This is the strongest direction because it is:

- niche
- uncrowded
- clinically meaningful
- marketplace-friendly
- technically aligned with MCP/A2A/FHIR
- easier to demo than abstract claim verification
- safer than diagnosis/treatment recommendation tools
- more original than prior authorization automation

Final tagline:

> **LoopGuard closes the gap between AI recommendation and real clinical action.**
