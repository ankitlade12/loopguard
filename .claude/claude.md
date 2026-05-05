# LoopGuard — Project Context for Claude Code

## What This Project Is

LoopGuard is an **A2A/MCP healthcare agent that turns every AI-generated clinical recommendation into a trackable obligation, monitors FHIR resources to verify whether the loop actually closed, and escalates when a patient is at risk of falling through the cracks.**

It is NOT a diagnosis engine, NOT a prior-authorization drafter, NOT a clinical chatbot, and NOT a generic FHIR summarizer. It is a **workflow-safety / accountability layer** that other healthcare agents call after they create a recommendation. The product surfaces three primitives only: **Handoff Contract** (an obligation), **Closure Check** (a FHIR-grounded verification), and **Audit Receipt** (a defensible trail of what was checked and what was missing).

**Tagline:** _Healthcare agents should not just make recommendations. They should make sure someone owns the next step._
**Core line:** _LoopGuard closes the gap between AI recommendation and real clinical action._

**Read these before starting any work, in order:**

1. `LoopGuard_Project_Idea.md` — canonical product + build spec (sections: Problem → Core Concept → MVP Scope → MCP Superpower Design → A2A Workflow → Technical Architecture → MVP Implementation Plan)
2. `docs/plans/<latest>` — current task-level plan(s) for the slice in flight
3. `.claude/known_issues.md` — accumulated non-obvious fixes from prior sessions

The Project Idea is the source of truth for **product intent and clinical safety rules**. When this file (`claude.md`) and the Project Idea conflict on **product intent or safety rules**, the Project Idea wins. When they conflict on **engineering mechanism**, this file wins (it captures decisions made after the idea was drafted).

## Hackathon Submission Requirements (Agents Assemble — Healthcare AI Endgame)

LoopGuard is a submission to the **Agents Assemble** hackathon on Devpost (`https://agents-assemble.devpost.com/`). Hard requirements override anything else in this file:

- **Deadline:** Monday, **May 11, 2026, 11:00 PM EDT**. Build cadence must reserve the final 24–48h for publication + video.
- **Pick exactly one technical path (LoopGuard does both — primary path = A2A, secondary path = MCP):**
  - **Path A — MCP Server**: exposes the five LoopGuard tools any agent can call.
  - **Path B — A2A-enabled Agent**: handles the radiology → LoopGuard → scheduler → care-coordinator → patient-communication workflow via Agent-to-Agent protocol.
- **Stage One Technical Qualification (all three are gates — fail any → DQ):**
  1. **Protocol adherence** — explicitly built as MCP Server OR A2A-enabled Agent.
  2. **Marketplace verified** — successfully published to the **Prompt Opinion Marketplace** with a functional configuration. _This is the single highest-leverage non-code deliverable._
  3. **Platform integration** — discoverable and invokable directly within the Prompt Opinion Platform.
- **Required deliverables:**
  - Devpost submission with text description of features/functionality
  - URL to the published project in the Prompt Opinion Marketplace
  - **Demo video < 3 minutes**, public on YouTube/Vimeo/Youku, **showing the project functioning within the Prompt Opinion platform** (not just on our local Streamlit/Next.js dashboard). No unlicensed third-party trademarks or copyrighted music.
- **Data restrictions (matches our existing rule):** synthetic or de-identified data only; any real PHI = immediate DQ.
- **Judging criteria (no public weighting):**
  1. **AI Factor** — must use Generative AI for something rule-based software can't do. The obligation extractor + escalation message generator are the LoopGuard answers; both must call an LLM live in the demo.
  2. **Potential Impact** — care-coordination failure is the pitch (delayed diagnosis, missed follow-ups, readmissions).
  3. **Feasibility** — synthetic FHIR + audit receipt + Marketplace listing are the feasibility evidence.
- **License:** no specific mandate; Apache 2.0 (chosen) is fine.

**Phase 8 (Demo Video)** must be redefined as "Publish to Prompt Opinion Marketplace + record demo of usage inside Prompt Opinion + Devpost write-up", not just a standalone screen recording. The dashboard we build under `backend/ui/` (or `frontend/`) is supplementary evidence, not the primary deliverable surface.

## Plugin Configuration

- **Superpowers**: PRIMARY development methodology. Follow its full phase workflow (Brainstorm → Spec → Plan → TDD → Subagent Dev → Review → Finalize). All non-trivial development goes through these phases. Skills to invoke proactively:
  - `superpowers:brainstorming` before creating any new feature/surface (a new MCP tool, a new agent, a new dashboard panel)
  - `superpowers:writing-plans` before touching code on multi-step tasks — output goes under `docs/plans/`
  - `superpowers:test-driven-development` before writing implementation code — golden tests for the auditor and closure checker are non-negotiable
  - `superpowers:subagent-driven-development` (preferred) or `superpowers:executing-plans` to execute task-level plans under `docs/plans/`
  - `superpowers:verification-before-completion` before claiming any work done — run the demo end-to-end, not just unit tests
  - `superpowers:requesting-code-review` before merging
- **Auto-memory**: ENABLED. Use the persistent memory system at `~/.claude/projects/-Users-ankithemantlade-Desktop-Hackathon-agents-assemble/memory/` for cross-session project memory (user role, feedback corrections, project state, external references). Save memories proactively when the user corrects an approach or confirms a non-obvious decision.
- **Code-Review**: ENABLED. Run `superpowers:requesting-code-review` before committing major slices.
- **Dev-Browser**: ENABLED for visual verification of the demo dashboard (red-to-green loop closure moment).
- **GSD**: DISABLED for this repository. If GSD conflicts with Superpowers, Superpowers takes precedence unconditionally.

## Tech Stack

### Backend (Python 3.12, uv-managed)

- **Framework**: FastAPI (async) with Pydantic v2 for all I/O contracts (Handoff Contracts, Closure Checks, Audit Receipts, FHIR resource shapes)
- **MCP server**: `mcp` Python SDK — exposes the five LoopGuard tools (`create_handoff_contract`, `check_loop_status`, `find_missing_closure_events`, `escalate_open_loop`, `generate_loop_audit_receipt`)
- **AI**: Anthropic Claude (or Gemini, depending on hackathon track) for obligation extraction + escalation message drafting. Temperature 0 for extraction; small temperature (0.3–0.5) for escalation drafting
- **FHIR**: synthetic JSON bundles in `backend/fhir/` for the MVP (no live FHIR server). Optionally `fhir.resources` lib for typed FHIR access
- **Storage**: in-memory contract store for the hackathon demo (a `dict[str, HandoffContract]`); SQLite stretch goal
- **HTTP client**: `httpx` (async) for any inter-agent A2A calls
- **Validation**: Pydantic v2 for ALL data structures crossing boundaries (HTTP request/response, LLM input/output, FHIR resource subsets, contract store shapes)
- **Linting/Format**: ruff
- **Type checking**: mypy strict + pydantic plugin
- **Testing**: pytest + pytest-asyncio + pytest-cov

### Frontend (Node 20+)

- **Framework**: Next.js 14 (App Router) + TypeScript 5 + React 18 — for polish; OR Streamlit (`backend/ui/dashboard.py`) for hackathon speed if Next.js carries too much overhead. Decide in Phase 1 plan and stick with it.
- **Styling**: Tailwind CSS + shadcn/ui (if Next.js path)
- **Charts**: minimal — the demo's punchline is a status card flipping red→green, not a chart
- **Icons**: lucide-react
- **Type generation**: Pydantic models → TypeScript types via `make types` (script wired in Phase 1, only if Next.js path)

### Infrastructure

- **Local dev**: `uvicorn backend.app:app --reload` for FastAPI; `npm run dev` for Next.js (or `streamlit run backend/ui/dashboard.py`)
- **Deployment**: Cloud Run or Modal (decide in Phase 7); the demo can also run locally during judging
- **Pre-commit**: ruff + mypy + file hygiene + branch protection on `main` (`.pre-commit-config.yaml`)
- **Quality gates**: commit-time only via pre-commit. CI/CD via GitHub Actions is a stretch goal.
- **Git workflow**: feature branches; PRs to `main`; conventional-commit log

## Architecture Principles — READ AND INTERNALIZE

1. **Three primitives only** — Handoff Contract, Closure Check, Audit Receipt. Do NOT add a generic clinical summarizer, prior-auth drafter, triage chatbot, or diagnosis engine. Scope creep dilutes the workflow-safety story that judges will reward.

2. **Accountability is a product feature, not a side-effect.** The Audit Receipt must be **visible** in the demo UI — beside every contract, show the trigger evidence, the expected closure, the actual closure (or `null`), and which agent created the obligation. If you find yourself hiding receipt data to make the dashboard look smoother, stop and rethink.

3. **Hybrid AI + rules**:
   - **AI does** obligation extraction (free-text recommendation → structured obligation), closure-condition generation (which FHIR resources prove completion), workflow interpretation (does this imply scheduling vs review vs communication vs medication action), and escalation message drafting (role-specific, clear, actionable).
   - **Rules do** date math (overdue vs not), FHIR resource existence checks, risk thresholding, escalation routing, and audit receipt generation. These stay deterministic so the system is explainable.
   - The AI does NOT decide whether a loop is open — it only structures the obligation. Closure status is computed by deterministic rules over FHIR resources.

4. **Synthetic FHIR data only.** No real PHI, no live hospital integration, no de-identified clinical records. The demo runs entirely on `backend/fhir/synthetic_bundles/` with at minimum two bundles:
   - `open_loop_bundle.json` — Patient + Encounter + DiagnosticReport + ServiceRequest (no Appointment, no Task, no Communication)
   - `closed_loop_bundle.json` — same plus Appointment, Task, Communication, AuditEvent
   The Patient is `synthetic-patient-123` ("Maya Thompson", age 58, ED visit for persistent cough) per the canonical demo.

5. **Sport-agnostic clinical scope, single canonical scenario for MVP.** The Suspicious Lung Nodule Follow-Up is the only scenario implemented end-to-end for the hackathon. Other use cases (lab follow-up, discharge, referral, postpartum) are documented as future work but not built.

6. **Structured outputs everywhere.** Every LLM call returns JSON validated against a Pydantic schema. NEVER consume free-text from the LLM. NEVER let the frontend render an LLM string directly without going through a typed model. If the LLM returns invalid JSON, retry up to 2 times with stricter framing, then fall back to a typed error response — do not improvise.

7. **Risk scoring is transparent rules, not a black-box model.** Use the table from `LoopGuard_Project_Idea.md` (Abnormal imaging finding = High; Follow-up overdue = High; No Appointment = High; etc.). Show the inputs (`overdue_days`, `missing_resources[]`, `clinical_trigger.type`) on the audit receipt. No hidden weighting.

8. **Defense in depth (three checkpoints):**
   1. **At extraction** — `obligation_extractor` validates that the structured obligation has a concrete `due_in_days`, `expected_fhir_resource`, and `owner`. If any field is missing, the contract is not created and the source agent gets a typed error.
   2. **At closure check** — `closure_checker` looks for the exact FHIR resource shape that proves completion (e.g., `Appointment.status == "booked"` AND `Appointment.specialty == "pulmonology"`). Substring matches do not count.
   3. **At audit receipt** — every receipt records what was checked, what was found, what was missing, and what was escalated. Receipts are append-only.

9. **Hackathon cadence, not enterprise cadence.** Ship a working end-to-end thin slice early (Phase 1 → Phase 4 = a contract round-trips through extract → check → escalate), then deepen. Do NOT over-engineer the contract store, the FHIR client, or the agent orchestration — but do NOT skip safety. Synthetic-data-only and structured-outputs are non-negotiable; everything else is.

10. **MVP acceptance is binary.** Track against this list, not against feature wishlists:
    - Hosted URL or local-demo-runnable from a fresh clone
    - Public repo (Apache 2.0)
    - README documents the demo scenario, the five MCP tools, and the synthetic-data scope
    - At least one Handoff Contract round-trips: created → checked (open_risk) → escalated → re-checked (closed) after the closed-loop bundle is loaded
    - Demo dashboard shows the red-to-green moment
    - Audit Receipt JSON is visible in the UI for the demo contract
    - Zero real-PHI references anywhere in the repo, demo, or video

## Self-Healing Development Principles (PCEC)

When a build, test, lint, or LLM call fails:

1. **PERCEIVE**: Read the full error. Classify it:
   - Dependency / import / env-var issue
   - Type error
   - Test logic error
   - API contract mismatch (frontend expects X, backend sends Y)
   - LLM output schema mismatch
2. **CLASSIFY**: Is it a root-cause failure or a symptom of an upstream contract drift?
3. **EVALUATE**: Pick the fix that addresses the root cause, not the one that silences the error fastest. **Never** weaken the closure checker to make a test pass — change the test or the FHIR fixture instead.
4. **COMMIT**: Apply the fix.
5. **VERIFY**: Re-run the specific failing test AND adjacent tests. For dashboard changes, use Dev-Browser to visually verify the red→green flip and audit receipt panel.
6. **RECORD**: If the fix was non-obvious, add it to `.claude/known_issues.md` with the error signature and resolution.

When an LLM call fails at runtime:

- NEVER silently swallow errors or fall back to placeholder content shown to the user
- Classify: transient (rate limit, 5xx, timeout) vs permanent (invalid request, schema mismatch, safety block)
- Transient: retry with exponential backoff, max 3 attempts
- Permanent (schema): retry once with stricter system prompt, then surface a structured error to the UI ("could not extract obligation; please retry or fill manually")
- Permanent (safety block): treat as a hard fail — do not show a partial card, do not auto-rewrite without user click

## Code Conventions

### Python (Backend)

- **Package management**: uv. `uv add` for deps, `uv run` for scripts, `uv sync --extra dev` to set up.
- **pyproject.toml** is the single source for deps and tool config. NO requirements.txt.
- **Python version**: 3.12 (pinned via `.python-version`).
- **Async**: `async def` for all FastAPI handlers and any function doing I/O (LLM calls, file reads of FHIR bundles, A2A inter-agent HTTP).
- **Type hints on ALL function signatures.** No `Any` unless truly unavoidable.
- **Pydantic v2 models for ALL data structures crossing boundaries** (HTTP request/response, LLM input/output, FHIR resource subsets, contract store shapes, audit receipts).
- **Logging via stdlib `logging` with structured fields**, never `print()`. Log LLM prompt+response (with token redaction) at DEBUG.
- **Max line length**: 100 characters.
- **Use `pathlib.Path`** not string paths.
- **Secrets via env vars only** — never hardcode `ANTHROPIC_API_KEY`, `GEMINI_API_KEY`, etc.

### TypeScript (Frontend, if Next.js path)

- **Functional components only.** No class components.
- **Props interfaces** defined inline or co-located with component.
- **Component files: PascalCase** (e.g., `ContractCard.tsx`, `LoopStatusBadge.tsx`, `AuditReceiptPanel.tsx`).
- **Utility files: camelCase** (e.g., `useApi.ts`, `formatDueDate.ts`).
- **All API types are GENERATED from backend Pydantic models** via `make types`. Do NOT hand-write types for `HandoffContract`, `ClosureCheckResult`, `AuditReceipt` — they will drift.
- **No `any` types.** Use `unknown` + type narrowing if needed.

### Git

- **Branch names**: `feature/<descriptive-slug>` (e.g., `feature/handoff-contract-schema`, `feature/closure-checker`, `feature/escalation-router`).
- **Commit messages**: conventional commits (`feat:`, `fix:`, `refactor:`, `test:`, `docs:`, `chore:`).
- **One logical change per commit.** Don't bundle unrelated changes.
- **PR description should reference the Project Idea section or the task-level plan** (e.g., "Implements `docs/plans/2026-05-04-phase-1-foundation-plan.md` Task 6 — Pydantic models for HandoffContract").
- **Pre-commit hooks gate every commit.** Don't skip with `--no-verify` unless explicitly authorized.
- Commit messages describe WHAT and WHY, not HOW.
- **NEVER add Claude as a commit author, co-author, or contributor.** This explicitly overrides the default Claude Code commit/PR templates. Forbidden in every commit and PR on this repo:
  - `Co-Authored-By: Claude ...` trailers
  - `🤖 Generated with [Claude Code](...)` footers
  - Setting Claude as git author or committer
  - Listing Claude in `CONTRIBUTORS` / `AUTHORS` / similar files
  - User instruction (2026-05-04): "dont add cluade as commit and contributor". Apply without asking.

## Directory Structure

Per `LoopGuard_Project_Idea.md` "Suggested Repo Structure", adapted for the team_usa scaffold pattern:

```
agents_assemble/
├── .claude/
│   ├── claude.md                       ← you are here (project-level Claude Code instructions)
│   ├── known_issues.md                 ← accumulated fixes across sessions
│   └── settings.local.json             ← local Claude Code config (gitignored)
├── docs/
│   ├── architecture.md                 ← layer-by-layer architecture (Phase 2)
│   ├── demo-script.md                  ← 3-minute demo script (Phase 7)
│   ├── sample-handoff-contract.md      ← canonical contract examples (Phase 2)
│   └── plans/                          ← per-task implementation plans (one per slice)
│       └── 2026-05-04-phase-1-foundation-plan.md
├── LoopGuard_Project_Idea.md           ← canonical product + build spec (PRESERVE; do not modify)
├── backend/
│   ├── app.py                          ← FastAPI app + lifespan + CORS
│   ├── config.py                       ← pydantic-settings
│   ├── routes/
│   │   ├── contracts.py                ← POST /api/contracts, GET /api/contracts/{id}
│   │   ├── status.py                   ← GET /api/contracts/{id}/status
│   │   └── escalate.py                 ← POST /api/contracts/{id}/escalate
│   ├── agents/
│   │   ├── loopguard_agent.py          ← orchestrator (Phase 6)
│   │   ├── radiology_followup_agent.py ← detects abnormal imaging follow-up (Phase 6)
│   │   ├── scheduler_agent.py          ← checks Appointment status (Phase 6)
│   │   ├── care_coordinator_agent.py   ← receives escalations (Phase 6)
│   │   └── patient_communication_agent.py ← drafts patient outreach (Phase 6)
│   ├── mcp/
│   │   ├── server.py                   ← MCP server entrypoint (Phase 5)
│   │   └── tools.py                    ← the five MCP tool implementations (Phase 5)
│   ├── fhir/
│   │   ├── client.py                   ← reads from synthetic_bundles/
│   │   ├── resources.py                ← typed Pydantic shapes for the FHIR subset we use
│   │   └── synthetic_bundles/
│   │       ├── open_loop_bundle.json   ← Phase 2 fixture (no Appointment)
│   │       └── closed_loop_bundle.json ← Phase 2 fixture (Appointment + Communication)
│   ├── contracts/
│   │   ├── schema.py                   ← HandoffContract, ClosureCondition, EscalationPlan (Phase 2)
│   │   ├── store.py                    ← in-memory contract store (Phase 2)
│   │   ├── extractor.py                ← LLM-based obligation extractor (Phase 3)
│   │   └── checker.py                  ← deterministic closure checker (Phase 4)
│   ├── ui/
│   │   └── dashboard.py                ← Streamlit dashboard if not using Next.js (Phase 7)
│   └── tests/
│       ├── conftest.py                 ← pytest fixtures (FastAPI client, sample contracts, FHIR bundles)
│       ├── test_contract_creation.py
│       ├── test_loop_status.py
│       ├── test_escalation.py
│       └── test_audit_receipt.py
├── frontend/                           ← Next.js + Tailwind + shadcn/ui (only if Next.js path chosen in Phase 1)
│   ├── app/
│   ├── components/
│   └── lib/
├── scripts/
│   ├── load_fhir_bundle.py             ← seed contract store from a synthetic bundle for demo
│   └── generate_typescript_types.py    ← Pydantic → TS types (only if Next.js path)
├── pyproject.toml                      ← single source of deps + tool config
├── Makefile                            ← setup / test / lint / format / dev / types / clean
├── .pre-commit-config.yaml
├── .python-version                     ← 3.12
├── .env.example                        ← ANTHROPIC_API_KEY (or GEMINI_API_KEY), LOG_LEVEL, etc.
├── LICENSE                             ← Apache 2.0
└── README.md
```

## Testing Strategy

- **Quality gates are commit-time only** (pre-commit). CI/CD is stretch.
- **Test tiers**:
  - **unit** — fast, isolated. Pydantic model round-trips, deterministic closure-checker rules, risk-score math, audit-receipt generation.
  - **integration** — multi-module flows (FastAPI route → contract store → mocked LLM extractor → response). Use `httpx.ASGITransport`. No live LLM.
  - **contract** — LLM I/O schema conformance against fixture transcripts. Run against recorded LLM responses, not the live API.
  - **e2e** — manual rehearsal: load `open_loop_bundle.json`, create contract, run check (expect `open_risk`), call escalate, load `closed_loop_bundle.json`, re-run check (expect `closed`). Pre-demo only.
- **Markers** (registered in `pyproject.toml`): `@pytest.mark.unit`, `@pytest.mark.integration`, `@pytest.mark.contract`. Select via `uv run pytest -m <marker>`.
- **No live LLM in any hermetic tier.** Use stub/mock for unit/integration; recorded transcripts for contract.
- **Closure checker must have golden tests**: at least 1 known-open input that produces `open_risk` for the right reasons, and 1 known-closed input that produces `closed` with the expected `closure_evidence[]`. These are the demo's safety net.
- **No network in unit/integration.** LLM calls all mocked.
- **Visual tests for dashboard**: use Dev-Browser to verify the contract card renders, the loop-status badge flips red→green when `closed_loop_bundle.json` is loaded, and the audit receipt panel shows trigger evidence + missing events.

## Implementation Phases

Adapted from `LoopGuard_Project_Idea.md` "MVP Implementation Plan" §1010+. Strict ordering — don't skip ahead, but do ship thin end-to-end first:

1. **Phase 1 — Foundation** — repo, license, README skeleton, Python/uv backend skeleton, Pydantic model stubs, FastAPI route stubs returning fixtures, pre-commit, `.env.example`. _See [`docs/plans/2026-05-04-phase-1-foundation-plan.md`](../docs/plans/2026-05-04-phase-1-foundation-plan.md)._
2. **Phase 2 — Synthetic FHIR Bundles + Handoff Contract Schema** — `open_loop_bundle.json` + `closed_loop_bundle.json`, Pydantic models for `HandoffContract`, `ClosureCondition`, `EscalationPlan`, in-memory `ContractStore`, FHIR client that reads bundles, sample contract docs.
3. **Phase 3 — Obligation Extractor** — LLM-based extraction from free-text recommendation → structured `HandoffContract`, prompt + Pydantic schema, contract tests with recorded transcripts, retry-on-invalid-JSON.
4. **Phase 4 — Closure Checker + Risk Scorer** — deterministic rules over FHIR resources, transparent risk-factor table, golden tests for open and closed bundles, structured `ClosureCheckResult`.
5. **Phase 5 — MCP Tools** — `create_handoff_contract`, `check_loop_status`, `find_missing_closure_events`, `escalate_open_loop`, `generate_loop_audit_receipt`. MCP server entrypoint. Each tool returns Pydantic-validated JSON.
6. **Phase 6 — A2A Agent Simulation** — Radiology Follow-Up Agent (creates recommendation), LoopGuard Agent (orchestrates), Scheduler Agent (checks Appointment), Care Coordinator Agent (receives escalation), Patient Communication Agent (drafts outreach). End-to-end thin slice.
7. **Phase 7 — Demo Dashboard** — four panels (Patient Timeline, Handoff Contract, Loop Status, Escalation), red→green flip on bundle swap, Audit Receipt panel, demo-script polish.
8. **Phase 8 — Demo Video** — 3-minute recording per `LoopGuard_Project_Idea.md` "Demo Script" section, with the red→green moment as the visual climax.

Each phase = one or more task-level plans under `docs/plans/`. Each plan = one logical PR.

## Data Scope and Restrictions (Non-Negotiable)

These rules override anything in `LoopGuard_Project_Idea.md` if there's a conflict:

### Permitted

- **Synthetic patient data only** — `synthetic-patient-123` ("Maya Thompson") and any additional synthetic patients you author for demo enrichment
- **Generated FHIR resources** in `backend/fhir/synthetic_bundles/` — must be obviously synthetic (round-numbered IDs, fictitious provider names, no real institution branding)
- **Public clinical guidelines** as background reference for what a "reasonable" follow-up window is (e.g., "pulmonology consultation within 14 days for suspicious nodule" is documented in public radiology guidance)

### Strictly prohibited (NEVER appear in code, fixtures, demo, video, or commit history)

- **Real PHI** — actual patient names, MRNs, dates of birth, SSNs, addresses, phone numbers, real provider names, real institution names beyond generic placeholders ("General Hospital" is fine, "Mayo Clinic" is not)
- **De-identified real clinical records** even from public datasets — keep the demo entirely synthetic so there is zero ambiguity about HIPAA scope
- **Diagnosis or treatment recommendations to real users** — LoopGuard is a workflow-safety layer, not a clinical decision tool; the LLM never tells anyone what to do medically, only what FHIR closure event is missing
- **Live FHIR server connections** in the hackathon build — no SMART-on-FHIR, no production sandbox endpoints, no patient portals

### Defense in depth (three enforcement points)

1. **At fixture creation** — every JSON file under `backend/fhir/synthetic_bundles/` must include `"meta": {"tag": [{"system": "http://terminology.hl7.org/CodeSystem/v3-ActReason", "code": "HTEST", "display": "test health data"}]}` on every resource, marking it as test data per FHIR convention.
2. **At LLM call** — system prompts include a "this is synthetic test data; never claim diagnostic authority; output only FHIR-grounded structured data" preamble.
3. **At UI render** — every dashboard surface includes a persistent "Synthetic data — for demonstration only" banner.

## Environment

Copy `.env.example` to `.env` and fill in:

```
ANTHROPIC_API_KEY=...                  # if using Claude for extraction (default)
# OR
GEMINI_API_KEY=...                     # if using Gemini for extraction
LLM_MODEL=claude-sonnet-4-6            # or gemini-1.5-pro, etc.
LOG_LEVEL=INFO
LOOPGUARD_ENV=dev|demo|prod
```

`.env` is gitignored. Never commit secrets. `.env.example` documents required keys with placeholder values.

## When In Doubt

1. Re-read the relevant section of `LoopGuard_Project_Idea.md`
2. Check `.claude/known_issues.md` for prior solutions
3. Follow Superpowers phases — don't skip planning or TDD
4. Synthetic-data-only over richness — when a fixture is tempting to enrich with real-looking detail, choose obviously fake instead
5. Three primitives over feature creep — Handoff Contract, Closure Check, Audit Receipt; if a new idea doesn't reduce to one of these, defer it
6. Visible accountability over hidden polish — the audit receipt is the differentiator; never hide it to "clean up" the UI
7. Ask the human if the Project Idea is ambiguous — better to clarify than guess
