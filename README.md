# LoopGuard

> **Healthcare agents should not just make recommendations. They should make sure someone owns the next step.**

LoopGuard is an A2A/MCP healthcare agent that turns every AI-generated clinical recommendation into a trackable obligation, monitors FHIR resources to verify whether the loop actually closed, and escalates when a patient is at risk of falling through the cracks.

## One-line pitch

LoopGuard converts agent recommendations into FHIR-grounded **Handoff Contracts**, then verifies whether the expected downstream FHIR resource (Appointment, Task, Communication) actually appeared. If it didn't, LoopGuard escalates to a care coordinator. The product surfaces three primitives only: **Handoff Contract**, **Closure Check**, **Audit Receipt**.

## Demo scenario — Suspicious Lung Nodule Follow-Up

A synthetic patient receives a chest CT. The radiology report says: _"Suspicious pulmonary nodule. Pulmonology follow-up recommended within 14 days."_ A Radiology Follow-Up Agent creates a recommendation. LoopGuard converts it into a Handoff Contract with a 14-day due date. Twenty-one days later, LoopGuard checks the patient record — no `Appointment`, no `Task`, no `Communication` exists. LoopGuard escalates to the Care Coordinator Agent. After the Scheduler Agent books the appointment and the Patient Communication Agent drafts outreach, LoopGuard re-checks and the loop closes. The dashboard's red "Open Risk" card flips to green "Loop Closed".

## The seven MCP tools

LoopGuard ships as an MCP server (`loopguard-mcp`) with seven tools:

1. **`create_handoff_contract`** — converts another agent's free-text recommendation into a structured, trackable obligation.
2. **`check_loop_status`** — reports whether the expected downstream FHIR event has occurred, with `loop_status` ∈ {`closed`, `open_pending`, `open_risk`}.
3. **`find_missing_closure_events`** — returns the exact FHIR resources still needed to close the loop.
4. **`escalate_open_loop`** — routes the unresolved obligation to the right downstream agent or human role with a drafted message.
5. **`generate_loop_audit_receipt`** — emits a defensible record of what was recommended, what was checked, what was missing, and what was escalated.
6. **`list_open_loops_for_patient`** — enumerates every contract whose latest closure check is not `closed` for a given patient. Lets a coordinating agent ask "what's still open for this patient?" without scanning the full contract list.
7. **`get_contract_history`** — returns the full audit trail for a contract (created → every closure check → escalations, oldest first). Powers chain-of-custody views.

See `LoopGuard_Project_Idea.md` for the full tool I/O specifications.

## Synthetic data scope

> LoopGuard runs entirely on synthetic FHIR data. It does not connect to live FHIR servers, does not ingest real patient records (PHI or de-identified), and does not provide diagnostic or treatment recommendations to real users. It is a workflow-safety layer that verifies whether expected downstream FHIR resources exist for a given recommendation.

Every synthetic FHIR resource in `backend/fhir/synthetic_bundles/` is tagged with the FHIR test-data marker (`v3-ActReason` code `HTEST`).

## Quickstart

Requires Python 3.12 and [uv](https://docs.astral.sh/uv/).

```bash
# Install dependencies
uv sync --extra dev

# Install pre-commit hooks
uv run pre-commit install

# Run the FastAPI backend
make dev   # → http://localhost:8000

# Run the Streamlit dashboard (Phase 7)
make dashboard   # → http://localhost:8501

# Run tests
make test
```

Copy `.env.example` to `.env` and fill in either `ANTHROPIC_API_KEY` or `GEMINI_API_KEY` (the obligation extractor in Phase 3 needs an LLM provider).

## Repo layout

See `.claude/claude.md` for the full directory map and architecture principles. High-level:

- `LoopGuard_Project_Idea.md` — canonical product + build spec
- `.claude/` — Claude Code project context + known-issues log
- `docs/plans/` — task-level implementation plans (one per logical PR)
- `backend/` — FastAPI app, MCP server, agents, FHIR client, contract store, dashboard
- `frontend/` — optional Next.js shell (only if the Next.js path is chosen in Phase 1 Task 10)
- `scripts/` — bundle loaders + type-gen utilities

## Implementation roadmap

Phased per `.claude/claude.md` "Implementation Phases":

1. **Phase 1 — Foundation** — repo skeleton, FastAPI route stubs, Pydantic models, synthetic bundles _(in progress — see `docs/plans/2026-05-04-phase-1-foundation-plan.md`)_
2. **Phase 2 — Synthetic FHIR Bundles + Handoff Contract Schema deepening**
3. **Phase 3 — Obligation Extractor (LLM)**
4. **Phase 4 — Closure Checker + Risk Scorer**
5. **Phase 5 — MCP Tools**
6. **Phase 6 — A2A Agent Simulation**
7. **Phase 7 — Demo Dashboard**
8. **Phase 8 — Demo Video**

## Hackathon

Submission to **Agents Assemble — The Healthcare AI Endgame** on Devpost (deadline **2026-05-11, 11:00 PM EDT**). The project will be published to the Prompt Opinion Marketplace as either an MCP server (the seven LoopGuard tools) or an A2A-enabled agent — see `.claude/claude.md` "Hackathon Submission Requirements" for the deliverables checklist.

## License

Apache 2.0. See [`LICENSE`](LICENSE).
