# LoopGuard Demo Script — 3 Minutes (Ankit + Sai dialogue)

Hard cap: **180 seconds**. Hackathon rule says <3 minutes; we plan for **2:50 with 10s buffer**.

**Recording surface:** screen recording inside Prompt Opinion's Launchpad — the **LoopGuard Demo Agent** chat (the platform-spawned agent that fronts our published MCP server). The hackathon judges require footage of the project functioning *within Prompt Opinion*, not on a standalone dashboard.

**Format:** two-person presentation. **Ankit drives the demo** (pastes prompts, navigates the UI). **Sai narrates the story** (story arc, AI Factor, audit-receipt point). Both names appear in the credits.

**Prompts shown on-screen are plain English** — the LLM-powered LoopGuard Demo Agent picks the right MCP tool. We never type tool names.

---

## Pre-recording checklist (T-5 minutes)

- [ ] `curl https://loopguard.onrender.com/health` returns 200 (warm the cold start — see `docs/submission-readiness.md` §2)
- [ ] Run a second `curl /health` — under 500ms confirms the dyno is warm
- [ ] Render dyno restarted within the last hour so the in-memory contract store is empty (no stale contracts in `list_open_loops_for_patient` results)
- [ ] LoopGuard MCP server shows "Published" in Marketplace Studio → MCP Servers
- [ ] LoopGuard Demo Agent in Prompt Opinion is open with **Show Tool Calls = ON**
- [ ] Browser at 100% zoom, full-screen, no notifications, Do Not Disturb on
- [ ] Audio levels checked on both mics; one person on push-to-talk if you have it
- [ ] Stopwatch / timer visible to whoever is narrating

---

## Storyboard — two voices, six beats

Word counts target ~110 wpm conversational pace. Total spoken: ~330 words.

### 0:00 – 0:15 — Hook (15s)

**[On screen: title card — "LoopGuard" with the tagline below]**

> **Sai:** Healthcare's number-one source of preventable harm isn't a wrong diagnosis — it's the moment after a doctor says "follow up on this in two weeks" and nobody actually does.

> **Ankit:** And AI agents are about to make that ten times worse, generating recommendations at volume with no one tracking whether they actually got acted on. That's the gap LoopGuard closes.

**[Cross-fade to the LoopGuard Demo Agent chat in Prompt Opinion]**

---

### 0:15 – 0:45 — Patient + create the contract (30s)

> **Sai:** Meet synthetic-patient-123 — an ED visit where the CT chest comes back showing a suspicious pulmonary nodule. Radiology recommends pulmonology follow-up within 14 days.

**[Ankit pastes the first prompt — plain English, no tool name:]**

```
Patient synthetic-patient-123 had a CT chest today showing a suspicious pulmonary nodule. Radiology recommends pulmonology follow-up within 14 days. Track this. Source agent: Radiology Follow-Up Agent. Evidence: DiagnosticReport/ct-chest-001.
```

**[Tool call surface shows: `create_handoff_contract`. Response panel shows the structured contract JSON.]**

> **Sai:** Behind the scenes, our MCP tool just called Claude to extract the obligation. The LLM read one English sentence and produced a typed FHIR-grounded contract — specialty pulmonology, due in fourteen days, escalation routed to a care coordinator. None of that was hard-coded. That's the AI Factor.

---

### 0:45 – 1:20 — The red moment (35s)

**[Ankit pastes:]**

```
It's been 21 days since we logged the lung-nodule case. Has anything actually happened? Check against the open bundle.
```

**[Tool call: `check_loop_status`. Response shows `loop_status: open_risk`, `risk_level: high`, missing Appointment + Communication.]**

> **Ankit:** Twenty-one days have passed. Our deterministic checker reads the patient's FHIR resources and finds no Appointment, no Communication. Loop is open and overdue.

**[Ankit pastes:]**

```
Show me everything still outstanding for synthetic-patient-123.
```

**[Tool call: `list_open_loops_for_patient` — a NEW tool. Returns the open contract.]**

> **Sai:** That patient-scoped queue is one of the new tools we shipped — any coordinating agent can ask LoopGuard "what's still open for this patient?" without scanning the global list. It's how we make this primitive plug into a real care-coordination workflow.

**[Ankit pastes:]**

```
Hand off the lung-nodule case to a care coordinator. High priority.
```

**[Tool call: `escalate_open_loop`. Response: `escalation_status: sent`.]**

---

### 1:20 – 1:55 — The green moment (35s)

> **Ankit:** Now imagine the scheduler agent and patient communication agent each act on the escalation. The Appointment gets booked, the patient gets contacted.

**[Ankit pastes:]**

```
The pulmonology appointment got booked and the patient was contacted. Re-check the lung-nodule loop against the closed bundle.
```

**[Tool call: `check_loop_status` again. Response flips to `loop_status: closed`, `closure_evidence` lists Appointment + Communication. The status badge in the UI flips red → green.]**

> **Sai:** Same checker, same code path — the only thing that changed is the FHIR bundle now contains the closure resources. Risk drops to low. The loop closes.

---

### 1:55 – 2:25 — Chain-of-custody + audit receipt (30s)

**[Ankit pastes:]**

```
Walk me through everything that's happened with the lung-nodule contract — the full chain of custody.
```

**[Tool call: `get_contract_history` — the second NEW tool. Response shows ordered events: created → status_checked (open_risk) → escalated → status_checked (closed).]**

> **Ankit:** Four events, in order, append-only. Created, checked overdue, escalated, checked closed. That's the chain of custody — every action that touched this obligation, who triggered it, when.

**[Ankit pastes:]**

```
I need the formal audit record for the lung-nodule contract.
```

**[Tool call: `generate_loop_audit_receipt`. Response shows status: closed, escalated: true, actual_closure: Appointment/pulm-appointment-001.]**

> **Sai:** And the audit receipt is the artifact — what was recommended, what was checked, what was missing, what was escalated, and what actually closed it. That receipt is what makes the workflow-safety claim verifiable post-hoc. Most LLM-only systems can't offer that.

---

### 2:25 – 2:50 — Why this matters (25s)

**[On screen: end card with seven tool names + "SHARP-on-MCP" badge + GitHub link]**

> **Sai:** Most agents on the marketplace generate a recommendation. LoopGuard makes sure the next step actually happens. We're not the next clinical decision support system — we're the accountability layer the others can compose with.

> **Ankit:** Seven MCP tools. SHARP-on-MCP compliant. Live SMART-on-FHIR path wired and unit-tested. Synthetic data only for the demo. Three patient scenarios end-to-end — lung nodule, hyperkalemia, postpartum hypertension. That's LoopGuard.

---

### 2:50 – 2:55 — Outro (5s)

**[End card holds. Fade to black at 2:55.]**

---

## Things NOT to show on camera

- Real PHI of any kind (we don't have any, but be careful about which patient row you click)
- The `LOOPGUARD_API_KEY` value (Marketplace Studio config screen will show it once — never have that screen on-camera)
- The `ANTHROPIC_API_KEY` value (only in Render's environment tab — don't open that tab on-camera)
- The Devpost submission form mid-edit (record it after the project is in good shape)
- Stack traces or 500 errors — if the demo breaks, stop, fix, restart the recording
- Cmd+Tab to a terminal with `.env` open

## Things to emphasize verbally

- **Synthetic data** — Sai mentions it explicitly in the close ("Synthetic data only for the demo")
- **MCP server** + **SHARP-on-MCP** — both named in Ankit's close
- **AI Factor** — Sai's "the LLM read one English sentence and produced a typed FHIR-grounded contract" is the load-bearing line
- **Audit receipt + chain of custody** — the differentiator versus other "AI generates a thing" hackathon entries

## Backup plan if Prompt Opinion misbehaves

If the Prompt Opinion UI hangs or the MCP server cold-starts mid-take:
1. Stop the recording
2. Hit `curl https://loopguard.onrender.com/health` to confirm the service is up
3. Refresh Prompt Opinion, start a new chat session (carries no state baggage)
4. Re-record from the last clean cue line

If Prompt Opinion completely fails for hours:
- Fallback: record the same flow via `curl` against `https://loopguard.onrender.com/mcp` plus the local FastAPI test surface, and document the platform issue in the Devpost write-up. Submit anyway — judging usually accepts a documented platform issue.

## Editing notes

- **No copyrighted music.** Hackathon rules forbid unlicensed third-party trademarks/music. Use silent or royalty-free background only.
- **Captions.** Add subtitles for both voices so judges scrubbing through can read along; label each line "Ankit" vs "Sai" in the captions.
- **Cuts:** between the six beats (0:15 / 0:45 / 1:20 / 1:55 / 2:25) the screen-recording can be lightly trimmed to drop tool-call latency. Keep the prompt-paste → response moments tight.
- **Resolution:** 1080p minimum.
- **Hosting:** YouTube unlisted is fine (rules require YouTube/Vimeo/Youku, public or unlisted both qualify).

## Bonus B-roll (not required, useful if you have time)

If you want to show range, after the main 3-min cut you can record an unlisted longer follow-up (5-10 min) showing:

- The same red→green flow on the **critical lab** scenario (synthetic-patient-456 / hyperkalemia → Task + Communication closure)
- The same red→green flow on the **postpartum HTN** scenario (synthetic-patient-987 / severe-range BP → Appointment + Communication closure)

These prove the closure rules are obligation-type-agnostic, not just for radiology follow-ups. Use the prompts in `docs/test-prompts.md` "Bonus" section.
