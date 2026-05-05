# LoopGuard Demo Script — 3 Minutes

Hard cap: **180 seconds**. Hackathon rule says <3 minutes; we plan for 2:50 with 10s buffer.

**Recording surface:** screen recording inside Prompt Opinion's web UI (the General Chat Agent or a fresh agent that can call the LoopGuard MCP tools). The hackathon judges require footage of the project functioning *within Prompt Opinion*, not on a standalone dashboard.

**Tools required during recording:**
- LoopGuard MCP server registered in Prompt Opinion Marketplace Studio (active)
- A Prompt Opinion agent with permission to call MCP tools
- A synthetic patient seeded ahead of time (Maya Thompson — see prep checklist)
- The pre-warmed Render service (`curl /health` 60–90s before recording to wake it)

---

## Pre-recording checklist (T-5 minutes)

- [ ] `curl https://loopguard-<hash>.onrender.com/health` returns 200 (warm the cold start)
- [ ] LoopGuard MCP server shows "active" in Marketplace Studio → MCP Servers
- [ ] Synthetic patient `Maya Thompson` exists in Patient Data with at least one Encounter and a CT chest DiagnosticReport (we'll mock this in the demo script via the agent's prompt — no real FHIR seeding needed for the synthetic-bundle path)
- [ ] One agent enabled and configured to use LoopGuard tools
- [ ] Browser zoom set to 100%; window sized so the agent UI is centered; no notifications visible
- [ ] Audio levels checked
- [ ] Stopwatch / timer visible

---

## Storyboard

### 0:00 – 0:20 — The hook (20 s)

**Voice-over (one take):**

> "Most healthcare AI hackathon teams build agents that *generate* something — summaries, prior-auth drafts, triage advice. The problem we're solving is the gap *after* the recommendation. AI agents can recommend a follow-up, but if no one verifies the patient actually got it, that recommendation just becomes another open loop in the chart. LoopGuard closes that gap."

**On screen:** title card with the LoopGuard tagline:
> *"Healthcare agents shouldn't just make recommendations. They should make sure someone owns the next step."*

---

### 0:20 – 0:50 — Patient + recommendation (30 s)

**Voice-over:**

> "Meet Maya Thompson — a synthetic 58-year-old who came into the ED with a persistent cough. Her CT chest shows a suspicious pulmonary nodule. Pulmonology follow-up is recommended within 14 days."

**On screen:**
1. Click into the synthetic patient `Maya Thompson` in Prompt Opinion's patient list
2. Briefly show the synthetic record (DiagnosticReport conclusion text in the side panel)

**Cue line in the agent chat:**

> *"Open a LoopGuard handoff contract for Maya Thompson. The radiology team flagged a suspicious pulmonary nodule on her CT chest — pulmonology follow-up is recommended within 14 days."*

---

### 0:50 – 1:20 — LoopGuard creates the contract (30 s)

The Prompt Opinion agent calls the **`create_handoff_contract`** MCP tool. The LoopGuard server runs the LLM extractor and returns the structured contract.

**Voice-over:**

> "Behind the scenes, LoopGuard's MCP tool just called Claude to extract the obligation. It produced a structured Handoff Contract: clinical trigger is abnormal imaging, obligation is specialist follow-up, expected resource is an Appointment with pulmonology, due in 14 days, owned by the care coordinator. None of that was hard-coded — the LLM wrote it from one English sentence."

**On screen:** the agent's response panel shows the returned `HandoffContract` JSON (or rendered markdown). Highlight or zoom on:
- `obligation.expected_specialty: "pulmonology"`
- `obligation.due_in_days: 14`
- `escalation.risk_level_if_overdue: "high"`

---

### 1:20 – 1:55 — The red moment: open loop detected (35 s)

**Cue line in chat:**

> *"It's been 21 days since the contract was created. Run check_loop_status with bundle="open" and as_of_days_after_creation=21."*

The agent calls **`check_loop_status`**. LoopGuard's deterministic checker reads the synthetic FHIR bundle and finds no Appointment, no Communication.

**Voice-over:**

> "Twenty-one days have passed. LoopGuard runs a deterministic check against the patient's FHIR resources — and there's no Appointment, no Communication, no Task. The loop is at risk. Risk level: high. Days overdue: seven."

**On screen:** agent reply showing:
- `loop_status: "open_risk"` 🔴
- `risk_level: "high"`
- `missing_events`: Appointment, Communication
- `risk_reasons`: "Follow-up overdue by 7 days", "Triggering event is abnormal imaging result"

**Cue line:** *"Escalate this to the Care Coordinator Agent."*

The agent calls **`escalate_open_loop`**. Audit receipt now shows `escalated: true`.

---

### 1:55 – 2:30 — The green moment: loop closes (35 s)

**Cue line:**

> *"The Scheduler Agent just booked the appointment. Re-check status with bundle="closed"."*

The agent calls **`check_loop_status`** again, this time pointing at the closed-loop synthetic bundle (which has the Appointment + Communication). The deterministic checker resolves both closure conditions.

**Voice-over:**

> "Now Maya has a booked pulmonology appointment and a patient communication record. LoopGuard re-checks against FHIR, both closure conditions resolve, and the loop closes. Risk drops to low. The audit receipt records what was recommended, what was checked, what was missing, what was escalated, and what finally closed it. That receipt is the artifact — a defensible trail every clinical workflow can produce."

**On screen:**
- `loop_status: "closed"` ✅
- `closure_evidence`: `Appointment/pulm-appointment-001`, `Communication/patient-message-001`
- Final `generate_loop_audit_receipt` output with `actual_closure: "Appointment/pulm-appointment-001"`, `escalated: true`

The visual punch: the status badge flips from red **Open Risk** to green **Loop Closed**.

---

### 2:30 – 2:50 — Why this matters (20 s)

**Voice-over:**

> "Most agents in this marketplace will help you generate the next step. LoopGuard makes sure the next step actually happens. It plugs in via MCP — any healthcare agent can register an obligation with LoopGuard and get back a defensible audit trail. Five tools. SHARP-on-MCP compliant. Synthetic data only. That's it."

**On screen:** end card with:
- Five tool names
- SHARP-on-MCP badge
- GitHub link: `github.com/ankitlade12/loopguard`

---

### 2:50 – 2:55 — Outro (5 s)

End card holds. Fade to black at 2:55.

---

## Things NOT to show on camera

- Real PHI of any kind (we don't have any, but be careful about which patient row you click)
- The `LOOPGUARD_API_KEY` value (Marketplace Studio config screen will show it once — never have that screen on-camera)
- The `ANTHROPIC_API_KEY` value (only in Render's environment tab — don't open that tab on-camera)
- The Devpost submission form mid-edit (record it after the project is in good shape)
- Stack traces or 500 errors — if the demo breaks, stop, fix, restart the recording

## Things to emphasize verbally

- **Synthetic data** — at least once, ideally twice ("synthetic patient", "synthetic FHIR")
- **MCP server** + **SHARP-on-MCP** — the Stage One Technical Qualification gate evidence
- **AI Factor**: the LLM does what regex can't — categorical mapping from English to FHIR-grounded structure
- **Audit receipt** — the differentiator versus other "AI generates a thing" hackathon entries

## Backup plan if Prompt Opinion misbehaves

If during recording the Prompt Opinion UI hangs or the MCP server cold-starts mid-take:
1. Stop the recording
2. Hit `curl $SERVICE_URL/health` to confirm the service is up
3. Restart the agent conversation
4. Re-record from the last clean cue line

If Prompt Opinion completely fails during the recording window:
- Fallback: record the same flow via the local Streamlit dashboard (Phase 7 — wired to the same FastAPI backend) + show the live MCP server responding to a `curl` against `https://loopguard-<hash>.onrender.com/mcp`. This satisfies the "functioning project" clause even if not "inside Prompt Opinion." Submit anyway — judging usually accepts a documented platform issue.

## Editing notes

- **No copyrighted music.** Hackathon rules forbid unlicensed third-party trademarks/music. Use silent or royalty-free background only.
- **Captions.** Add subtitles for the voice-over so judges scrubbing through can read along.
- **Cuts:** between the four major beats (0:20 / 0:50 / 1:55 / 2:30) the screen-recording can be lightly trimmed. Keep the agent-call → agent-response moments tight.
- **Resolution:** 1080p minimum.
- **Hosting:** YouTube unlisted is fine (rules require YouTube/Vimeo/Youku, public or unlisted both qualify).
