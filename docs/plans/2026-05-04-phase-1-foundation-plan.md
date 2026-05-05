# Phase 1 — Foundation Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use `superpowers:subagent-driven-development` (recommended) or `superpowers:executing-plans` to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking. Before claiming any task complete, invoke `superpowers:verification-before-completion`.

**Goal:** Stand up the LoopGuard skeleton end-to-end — repo + license + README, Python/uv backend with FastAPI route stubs returning Pydantic-validated mock responses, in-memory contract store, synthetic FHIR bundle stubs, pre-commit hygiene, `.env.example`, and a thin local-run path — so that Phase 2 (synthetic FHIR bundles + Handoff Contract schema deepening) can begin against a working skeleton.

**Out of scope for this phase:** real obligation extraction (Phase 3), deterministic closure checking logic (Phase 4), MCP tool exposure (Phase 5), agent orchestration (Phase 6), demo dashboard polish (Phase 7), demo video (Phase 8). Routes return mock fixtures only. The closure checker returns a hard-coded `open_risk` for the open-loop sample id and `closed` for the closed-loop sample id. _See `.claude/claude.md` "Implementation Phases" for phase ordering._

**Architecture:** Backend is a single FastAPI app under `backend/` with three route modules (`contracts`, `status`, `escalate`) returning Pydantic-validated mock responses. The contract store is an in-memory `dict[str, HandoffContract]` for the hackathon. Synthetic FHIR bundles live under `backend/fhir/synthetic_bundles/`. The dashboard decision (Streamlit vs Next.js) is made in Task 10. Pre-commit gates ruff + mypy.

**Tech Stack:** Python 3.12, uv, Pydantic 2.x, FastAPI, pytest, ruff, mypy. Frontend: TBD in Task 10 (Streamlit `backend/ui/dashboard.py` for hackathon speed OR Next.js `frontend/` for polish).

---

## Starting State

Repo currently contains:

- `LoopGuard_Project_Idea.md` — canonical product + build spec (PRESERVE; do not modify)
- `.claude/claude.md`, `.claude/known_issues.md` — Claude Code project context

No source code, no `.git`, no dependencies installed yet, no FHIR fixtures.

---

## File Structure (after Phase 1 completes)

```
agents_assemble/
├── .claude/                                     (already present)
│   ├── claude.md
│   └── known_issues.md
├── .git/                                        (Task 1)
├── .gitignore                                   (Task 1)
├── .python-version                              (Task 2)
├── .pre-commit-config.yaml                      (Task 4)
├── .env.example                                 (Task 9)
├── LICENSE                                      (Task 1 — Apache 2.0)
├── README.md                                    (Task 1 — skeleton; deepened in later phases)
├── Makefile                                     (Task 2)
├── pyproject.toml                               (Task 2)
├── LoopGuard_Project_Idea.md                    (already present — DO NOT MODIFY)
├── backend/
│   ├── __init__.py                              (Task 3)
│   ├── app.py                                   (Task 7 — FastAPI app + lifespan + CORS)
│   ├── config.py                                (Task 7 — pydantic-settings)
│   ├── routes/
│   │   ├── __init__.py
│   │   ├── contracts.py                         (Task 8 — POST /api/contracts, GET /api/contracts/{id})
│   │   ├── status.py                            (Task 8 — GET /api/contracts/{id}/status)
│   │   └── escalate.py                          (Task 8 — POST /api/contracts/{id}/escalate)
│   ├── agents/                                  (Task 3 — empty package; populated in Phase 6)
│   ├── mcp/                                     (Task 3 — empty package; populated in Phase 5)
│   ├── fhir/
│   │   ├── __init__.py
│   │   ├── client.py                            (Task 8 — minimal bundle reader)
│   │   ├── resources.py                         (Task 6 — typed Pydantic shapes for the FHIR subset)
│   │   └── synthetic_bundles/
│   │       ├── open_loop_bundle.json            (Task 8 — minimal Patient + DiagnosticReport + ServiceRequest)
│   │       └── closed_loop_bundle.json          (Task 8 — same plus Appointment + Communication)
│   ├── contracts/
│   │   ├── __init__.py
│   │   ├── schema.py                            (Task 6 — HandoffContract, ClosureCondition, EscalationPlan)
│   │   ├── store.py                             (Task 6 — in-memory dict-backed store)
│   │   ├── extractor.py                         (Task 3 — placeholder; populated in Phase 3)
│   │   └── checker.py                           (Task 3 — placeholder; populated in Phase 4)
│   ├── ui/                                      (Task 3 — empty package; populated in Phase 7)
│   └── tests/
│       ├── __init__.py
│       ├── conftest.py                          (Task 5 — FastAPI test client + sample contract fixtures)
│       ├── test_models.py                       (Task 6 — round-trip serialization)
│       └── test_routes_smoke.py                 (Task 8 — 200 + schema check on each route)
├── frontend/                                    (Task 10 — only if Next.js path chosen)
└── scripts/
    ├── load_fhir_bundle.py                      (Task 11 — seed contract store from a synthetic bundle)
    └── generate_typescript_types.py             (Task 6 — only if Next.js path)
```

---

## Task 1: Repo init, license, README skeleton

**Files:**
- Create: `.git/` (via `git init`)
- Create: `.gitignore`
- Create: `LICENSE`
- Create: `README.md`

- [ ] **Step 1: Initialize git**

```bash
git -C /Users/ankithemantlade/Desktop/Hackathon/agents_assemble init -b main
```

- [ ] **Step 2: Create `.gitignore`**

Cover Python (`__pycache__/`, `.venv/`, `*.pyc`, `.mypy_cache/`, `.pytest_cache/`, `.ruff_cache/`), Node (`node_modules/`, `.next/`, `dist/`), env (`.env`, `.env.local`, `*.local`), IDE (`.vscode/`, `.idea/`), OS (`.DS_Store`), and Claude (`.claude/settings.local.json`).

- [ ] **Step 3: Create `LICENSE`** — Apache 2.0. Use the canonical Apache 2.0 text; copyright holder = "LoopGuard contributors".

- [ ] **Step 4: Create `README.md` skeleton** with these sections, each holding a single-line "TBD in Phase N" note where appropriate:
  - Project name + tagline (from `LoopGuard_Project_Idea.md`)
  - One-line pitch
  - Demo scenario (Suspicious Lung Nodule Follow-Up)
  - The five MCP tools (list + one-line each)
  - Synthetic-data scope and restrictions (verbatim disclaimer below)
  - Quickstart (`uv sync --extra dev`, `uv run uvicorn backend.app:app --reload`)
  - License (Apache 2.0)

  The `## Synthetic data scope` section MUST include this verbatim disclaimer:

  > LoopGuard runs entirely on synthetic FHIR data. It does not connect to live FHIR servers, does not ingest real patient records (PHI or de-identified), and does not provide diagnostic or treatment recommendations to real users. It is a workflow-safety layer that verifies whether expected downstream FHIR resources exist for a given recommendation.

- [ ] **Step 5: Stage but do not commit yet** (Tasks 1–4 land in one foundation commit).

```bash
git -C /Users/ankithemantlade/Desktop/Hackathon/agents_assemble add .gitignore LICENSE README.md
```

---

## Task 2: Python tooling — pyproject.toml, Makefile, .python-version

**Files:**
- Create: `pyproject.toml`
- Create: `Makefile`
- Create: `.python-version`

- [ ] **Step 1: Create `.python-version`** with content `3.12`.

- [ ] **Step 2: Create `pyproject.toml`**

```toml
[project]
name = "loopguard"
version = "0.1.0"
description = "Healthcare A2A/MCP agent that closes the loop on AI-generated clinical recommendations."
requires-python = ">=3.12"
dependencies = [
    "fastapi>=0.115.0",
    "uvicorn[standard]>=0.30.0",
    "pydantic>=2.0.0,<3.0.0",
    "pydantic-settings>=2.0.0",
    "python-dotenv>=1.0.0",
    "httpx>=0.27.0",
    # Phase 3+ deps added when those slices land:
    #   anthropic>=0.40.0           # obligation extractor
    #   mcp>=1.0.0                  # MCP server SDK (Phase 5)
    #   streamlit>=1.40.0           # if Streamlit dashboard path (Phase 7)
]

[project.optional-dependencies]
dev = [
    "pytest>=8.0.0",
    "pytest-asyncio>=0.24.0",
    "pytest-cov>=5.0.0",
    "ruff>=0.7.0",
    "mypy>=1.11.0",
    "pydantic-to-typescript>=2.0.0",
    "pre-commit>=3.7.0",
]

[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[tool.hatch.build.targets.wheel]
packages = ["backend"]

[tool.ruff]
line-length = 100
target-version = "py312"
src = ["backend", "scripts"]

[tool.ruff.lint]
select = ["E", "F", "I", "N", "UP", "B", "SIM", "RUF"]
ignore = ["E501"]

[tool.ruff.format]
quote-style = "double"
indent-style = "space"

[tool.mypy]
python_version = "3.12"
strict = true
warn_unreachable = true
warn_unused_ignores = true
plugins = ["pydantic.mypy"]

[tool.pytest.ini_options]
asyncio_mode = "auto"
testpaths = ["backend/tests"]
addopts = "-v --strict-markers --tb=short"
markers = [
    "unit: fast, isolated unit tests",
    "integration: multi-module flows with mocked LLM and FHIR client",
    "contract: LLM I/O schema conformance against recorded transcripts",
]
```

- [ ] **Step 3: Create `Makefile`** with targets:
  - `setup` — `uv sync --extra dev && uv run pre-commit install`
  - `dev` — `uv run uvicorn backend.app:app --reload --host 0.0.0.0 --port 8000`
  - `test` — `uv run pytest`
  - `test-unit` — `uv run pytest -m unit`
  - `lint` — `uv run ruff check . && uv run mypy backend`
  - `format` — `uv run ruff format . && uv run ruff check --fix .`
  - `types` — `uv run python scripts/generate_typescript_types.py` (no-op stub if Streamlit path chosen)
  - `clean` — remove `.venv`, `.mypy_cache`, `.pytest_cache`, `.ruff_cache`, `__pycache__`

- [ ] **Step 4: Run `uv sync --extra dev`** to materialize the `.venv`. Confirm `uv run python -c "import fastapi, pydantic, uvicorn"` succeeds.

---

## Task 3: Backend package skeleton

**Files:**
- Create: `backend/__init__.py`
- Create: `backend/agents/__init__.py`
- Create: `backend/mcp/__init__.py`
- Create: `backend/fhir/__init__.py`
- Create: `backend/contracts/__init__.py`
- Create: `backend/ui/__init__.py`
- Create: `backend/routes/__init__.py`
- Create: `backend/contracts/extractor.py` (placeholder)
- Create: `backend/contracts/checker.py` (placeholder)

- [ ] **Step 1: Create empty `__init__.py`** in each backend package directory listed above.

- [ ] **Step 2: Create placeholder `backend/contracts/extractor.py`** with a `NotImplementedError`-raising async function `extract_obligation(recommendation_text: str) -> "HandoffContract"`. This is filled in during Phase 3.

- [ ] **Step 3: Create placeholder `backend/contracts/checker.py`** with a stub `check_loop_status(contract_id: str, bundle: dict) -> "ClosureCheckResult"` that returns a hard-coded `open_risk` for `loop-contract-001` and `closed` for `loop-contract-002`. The real deterministic logic lands in Phase 4.

- [ ] **Step 4: Verify `uv run python -c "import backend.app, backend.contracts.schema, backend.contracts.store, backend.contracts.checker, backend.contracts.extractor"` succeeds** (after Tasks 6 + 7 land).

---

## Task 4: Pre-commit hooks

**Files:**
- Create: `.pre-commit-config.yaml`

- [ ] **Step 1: Create `.pre-commit-config.yaml`** with:
  - `pre-commit-hooks`: `trailing-whitespace`, `end-of-file-fixer`, `check-yaml`, `check-toml`, `check-merge-conflict`, `detect-private-key`, `no-commit-to-branch` (protect `main`)
  - `ruff` (lint + format)
  - `mypy` (with `additional_dependencies = ["pydantic>=2.0.0", "pydantic-settings>=2.0.0"]`)

- [ ] **Step 2: Install hooks** — `uv run pre-commit install`.

- [ ] **Step 3: Run hooks against all files** — `uv run pre-commit run --all-files`. Fix any violations.

---

## Task 5: Test infrastructure

**Files:**
- Create: `backend/tests/__init__.py`
- Create: `backend/tests/conftest.py`

- [ ] **Step 1: Create `conftest.py`** with fixtures:
  - `client` — `TestClient(app)` from `fastapi.testclient`
  - `sample_open_contract` — a `HandoffContract` matching `loop-contract-001` (the open-loop demo case)
  - `sample_closed_contract` — a `HandoffContract` matching `loop-contract-002` (the closed-loop demo case)
  - `open_loop_bundle` — loaded from `backend/fhir/synthetic_bundles/open_loop_bundle.json`
  - `closed_loop_bundle` — loaded from `backend/fhir/synthetic_bundles/closed_loop_bundle.json`

- [ ] **Step 2: Confirm `uv run pytest --collect-only`** finds the conftest without errors.

---

## Task 6: Pydantic models — HandoffContract, ClosureCondition, EscalationPlan, FHIR resource subset

**Files:**
- Create: `backend/contracts/schema.py`
- Create: `backend/contracts/store.py`
- Create: `backend/fhir/resources.py`
- Create: `backend/tests/test_models.py`

- [ ] **Step 1: Create `backend/contracts/schema.py`** with these Pydantic v2 models, derived from the JSON shapes in `LoopGuard_Project_Idea.md` "Handoff Contract Schema" §340 and the MCP tool I/O examples:

  - `ClinicalTrigger`: `type: Literal["abnormal_imaging_result", "critical_lab_value", "discharge_recommendation", "specialist_referral"]`, `description: str`, `evidence: list[str]` (FHIR resource refs like `"DiagnosticReport/ct-chest-001"`)
  - `Obligation`: `type: Literal["specialist_follow_up", "lab_review", "patient_communication", "appointment_booking", "task_assignment"]`, `description: str`, `expected_fhir_resource: str`, `expected_specialty: str | None`, `due_in_days: int`, `owner: Literal["care_coordinator", "primary_care", "specialist", "patient_communication_agent"]`
  - `ClosureCondition`: `resource: str` (FHIR resource type), `criteria: str` (human-readable rule, e.g., `"Appointment specialty equals pulmonology and status is booked"`)
  - `EscalationPlan`: `risk_level_if_overdue: Literal["low", "medium", "high"]`, `route_to: str`, `message: str`
  - `HandoffContract`: `contract_id: str`, `patient_id: str`, `created_by_agent: str`, `created_at: datetime`, `clinical_trigger: ClinicalTrigger`, `obligation: Obligation`, `closure_conditions: list[ClosureCondition]`, `escalation: EscalationPlan`
  - `ClosureCheckResult`: `loop_status: Literal["closed", "open_risk", "open_pending"]`, `days_open: int`, `missing_events: list[str]`, `closure_evidence: list[str]`, `risk_level: Literal["low", "medium", "high"]`, `risk_reasons: list[str]`
  - `AuditReceipt`: `contract_id: str`, `source_agent: str`, `trigger_evidence: list[str]`, `expected_closure: str`, `actual_closure: str | None`, `status: Literal["closed", "open_risk", "open_pending"]`, `escalated: bool`, `checked_at: datetime`

- [ ] **Step 2: Create `backend/contracts/store.py`** with an `InMemoryContractStore` class:
  - `create(contract: HandoffContract) -> str` (returns `contract_id`)
  - `get(contract_id: str) -> HandoffContract | None`
  - `list_all() -> list[HandoffContract]`
  - `update_status(contract_id: str, result: ClosureCheckResult) -> None` (records the latest check; receipt history goes elsewhere in Phase 4)
  - Backed by a `dict[str, HandoffContract]`. Module-level singleton `contract_store = InMemoryContractStore()` for the demo.

- [ ] **Step 3: Create `backend/fhir/resources.py`** with minimal Pydantic shapes for the FHIR subset LoopGuard reads (NOT a full FHIR implementation — just enough for the demo):
  - `FHIRPatient`: `id`, `name` (free-form for synthetic patients)
  - `FHIRDiagnosticReport`: `id`, `status`, `code` (with `text`), `conclusion`, `subject` (reference to `Patient/<id>`)
  - `FHIRServiceRequest`: `id`, `status`, `intent`, `code`, `reasonReference`, `subject`
  - `FHIRAppointment`: `id`, `status`, `serviceCategory` or `specialty` shape, `participant` (with patient reference)
  - `FHIRTask`: `id`, `status`, `intent`, `code`, `for` (patient reference)
  - `FHIRCommunication`: `id`, `status`, `subject`, `recipient`, `payload`
  - `FHIRBundle`: `resourceType: Literal["Bundle"]`, `entry: list[dict]` (loose for now; Phase 2 tightens to a discriminated union)

  Allow extra fields (`model_config = ConfigDict(extra="allow")`) so unknown FHIR keys pass through without validation noise.

- [ ] **Step 4: Create `backend/tests/test_models.py`** with `@pytest.mark.unit` tests:
  - Round-trip every Pydantic model from JSON example → Pydantic → JSON, asserting equality after canonical serialization
  - Negative cases: invalid `loop_status` literal, invalid `due_in_days` (negative), missing required fields, malformed FHIR reference

- [ ] **Step 5: Run `uv run pytest -m unit backend/tests/test_models.py -v`** — all green.

---

## Task 7: FastAPI app skeleton — app.py, config.py

**Files:**
- Create: `backend/app.py`
- Create: `backend/config.py`

- [ ] **Step 1: Create `backend/config.py`** with a `Settings(BaseSettings)` class loading from `.env`:
  - `anthropic_api_key: str | None = None`
  - `gemini_api_key: str | None = None`
  - `llm_model: str = "claude-sonnet-4-6"`
  - `log_level: str = "INFO"`
  - `loopguard_env: Literal["dev", "demo", "prod"] = "dev"`
  - Module-level `settings = Settings()`

- [ ] **Step 2: Create `backend/app.py`** with:
  - FastAPI app instance with `title="LoopGuard"`, `version="0.1.0"`
  - CORS middleware (`allow_origins=["http://localhost:3000", "http://localhost:8501"]` for Next.js + Streamlit)
  - `lifespan` context manager (placeholder for now; Phase 3+ wires the LLM client)
  - `GET /health` returning `{"status": "ok", "version": "0.1.0"}`
  - Wire up `routes.contracts.router`, `routes.status.router`, `routes.escalate.router` (created in Task 8)

- [ ] **Step 3: Run `uv run uvicorn backend.app:app --reload`** and confirm `curl http://localhost:8000/health` returns 200.

---

## Task 8: Route stubs + minimal FHIR bundle fixtures

**Files:**
- Create: `backend/routes/contracts.py`
- Create: `backend/routes/status.py`
- Create: `backend/routes/escalate.py`
- Create: `backend/fhir/client.py`
- Create: `backend/fhir/synthetic_bundles/open_loop_bundle.json`
- Create: `backend/fhir/synthetic_bundles/closed_loop_bundle.json`
- Create: `backend/tests/test_routes_smoke.py`

- [ ] **Step 1: Create `backend/fhir/synthetic_bundles/open_loop_bundle.json`** containing a FHIR `Bundle` with:
  - `Patient/synthetic-patient-123` (name "Maya Thompson", `meta.tag` = HTEST)
  - `Encounter/ed-visit-001` (ED visit for persistent cough)
  - `DiagnosticReport/ct-chest-001` (final, "CT Chest", conclusion = "Suspicious pulmonary nodule. Pulmonology follow-up recommended within 14 days.")
  - `ServiceRequest/pulmonology-referral-001` (active, intent=order, code="Pulmonology referral", reasonReference → `DiagnosticReport/ct-chest-001`)
  - **No** `Appointment`, **no** `Task`, **no** `Communication`. This is the open-loop case.

  Every resource includes `"meta": {"tag": [{"system": "http://terminology.hl7.org/CodeSystem/v3-ActReason", "code": "HTEST", "display": "test health data"}]}`.

- [ ] **Step 2: Create `backend/fhir/synthetic_bundles/closed_loop_bundle.json`** — identical to the open-loop bundle, plus:
  - `Appointment/pulm-appointment-001` (status=booked, specialty=pulmonology, participant → `Patient/synthetic-patient-123`)
  - `Task/follow-up-task-001` (status=completed, code="Pulmonology follow-up", for → `Patient/synthetic-patient-123`)
  - `Communication/patient-message-001` (status=completed, recipient → `Patient/synthetic-patient-123`, payload = "Reminder: pulmonology appointment booked for follow-up.")

- [ ] **Step 3: Create `backend/fhir/client.py`** with a minimal `FHIRBundleReader`:
  - `load_bundle(path: pathlib.Path) -> dict` — reads JSON
  - `find_resources(bundle: dict, resource_type: str) -> list[dict]` — filters `bundle["entry"]` by `resource.resourceType`
  - `find_by_id(bundle: dict, ref: str) -> dict | None` — resolves `ResourceType/id` references

- [ ] **Step 4: Create `backend/routes/contracts.py`**:
  - `POST /api/contracts` — accepts `{patient_id, source_agent, recommendation, evidence_refs}` (loose for now; Phase 3 plugs in the LLM extractor). Returns a hard-coded `HandoffContract` matching `loop-contract-001` for the canonical demo recommendation, otherwise echoes back a stub contract. Stores it via `contract_store.create()`.
  - `GET /api/contracts/{contract_id}` — returns the stored `HandoffContract`, or 404.

- [ ] **Step 5: Create `backend/routes/status.py`**:
  - `GET /api/contracts/{contract_id}/status?bundle=open|closed` — calls `checker.check_loop_status` (Task 3 stub) with the named bundle. Returns `ClosureCheckResult`.

- [ ] **Step 6: Create `backend/routes/escalate.py`**:
  - `POST /api/contracts/{contract_id}/escalate` — accepts `{risk_level, route_to}`, returns a hard-coded `{"escalation_status": "sent", "assigned_to": route_to, "message": "..."}`. Real escalation message generation lands in Phase 6.

- [ ] **Step 7: Create `backend/tests/test_routes_smoke.py`** with `@pytest.mark.integration` tests:
  - `POST /api/contracts` with the canonical recommendation returns 200 + a valid `HandoffContract`
  - `GET /api/contracts/loop-contract-001` returns 200 with the stored contract
  - `GET /api/contracts/loop-contract-001/status?bundle=open` returns `loop_status="open_risk"`
  - `GET /api/contracts/loop-contract-001/status?bundle=closed` returns `loop_status="closed"`
  - `POST /api/contracts/loop-contract-001/escalate` returns 200 + `escalation_status="sent"`

- [ ] **Step 8: Run `uv run pytest -m integration backend/tests/test_routes_smoke.py -v`** — all green.

---

## Task 9: .env.example

**Files:**
- Create: `.env.example`

- [ ] **Step 1: Create `.env.example`**:

```
# LLM provider — pick one and fill in the corresponding key
ANTHROPIC_API_KEY=
GEMINI_API_KEY=

# Default model identifier (matches whichever provider you use)
LLM_MODEL=claude-sonnet-4-6

# Logging + environment
LOG_LEVEL=INFO
LOOPGUARD_ENV=dev
```

- [ ] **Step 2: Confirm `.env` is gitignored** (added in Task 1's `.gitignore`).

---

## Task 10: Frontend decision — Streamlit (default for hackathon) OR Next.js (stretch)

**Files (Streamlit path, default):**
- Create: `backend/ui/dashboard.py` (placeholder — full panels land in Phase 7)

**Files (Next.js path, stretch):**
- Create: `frontend/package.json`, `frontend/next.config.mjs`, `frontend/tsconfig.json`, `frontend/tailwind.config.ts`, `frontend/postcss.config.mjs`, `frontend/eslint.config.mjs`, `frontend/app/layout.tsx`, `frontend/app/page.tsx`, `frontend/app/dashboard/page.tsx`, `frontend/lib/api.ts`, `frontend/src/types/generated.ts`

- [ ] **Step 1: Decide which path** based on team bandwidth. For a 24–48h hackathon with one or two contributors, default to **Streamlit**. The judges' visual moment (red→green flip) is achievable in Streamlit with much less overhead.

- [ ] **Step 2 (Streamlit path)**: Create `backend/ui/dashboard.py` as a stub:
  - Title: "LoopGuard — Synthetic Demo"
  - Persistent banner: `st.warning("Synthetic data — for demonstration only.")`
  - Placeholder for the four panels (Patient Timeline, Handoff Contract, Loop Status, Escalation) — populated in Phase 7
  - Add `streamlit>=1.40.0` to `pyproject.toml` dependencies (uncomment from Task 2 §Step 2)
  - Add Makefile target `dashboard` — `uv run streamlit run backend/ui/dashboard.py`

- [ ] **Step 2 (Next.js path)**: Scaffold a Next.js 14 + Tailwind + shadcn/ui app under `frontend/`. Wire the `lib/api.ts` typed fetch helper to `http://localhost:8000`. Create a `scripts/generate_typescript_types.py` that uses `pydantic-to-typescript` to emit `frontend/src/types/generated.ts` from the models in Task 6.

- [ ] **Step 3: Run the dashboard locally** and verify the banner renders.

---

## Task 11: Bundle loader script

**Files:**
- Create: `scripts/load_fhir_bundle.py`

- [ ] **Step 1: Create `scripts/load_fhir_bundle.py`** — a small CLI that takes a bundle path and a contract id, calls `POST /api/contracts` with the canonical recommendation derived from the bundle's `DiagnosticReport.conclusion`, and prints the resulting `HandoffContract` JSON. Used to seed the demo before recording.

- [ ] **Step 2: Smoke test** — `uv run python scripts/load_fhir_bundle.py backend/fhir/synthetic_bundles/open_loop_bundle.json loop-contract-001` should print a contract with `loop_status` later checkable as `open_risk`.

---

## Phase 1 Definition of Done

- [ ] `uv sync --extra dev` succeeds from a fresh clone
- [ ] `make dev` starts the FastAPI server on `:8000`; `GET /health` returns 200
- [ ] `uv run pytest` runs unit + integration tiers green (no live LLM, no live FHIR)
- [ ] `uv run pre-commit run --all-files` is clean
- [ ] All seven Pydantic models from Task 6 round-trip in `test_models.py`
- [ ] Both synthetic FHIR bundles load via `FHIRBundleReader` and contain the expected resource counts (open: 4 resources; closed: 7 resources)
- [ ] `POST /api/contracts` → `GET /api/contracts/{id}/status?bundle=open` → `POST /api/contracts/{id}/escalate` → `GET /api/contracts/{id}/status?bundle=closed` round-trips in the smoke test (the thin end-to-end slice)
- [ ] Streamlit dashboard (or Next.js shell) renders the synthetic-data banner
- [ ] `LoopGuard_Project_Idea.md` is unmodified (verify with `git status`)
- [ ] Foundation commit lands on a feature branch (e.g., `feature/phase-1-foundation`) — NO `Co-Authored-By: Claude` trailer, NO `Generated with Claude Code` footer

## Verification

Before marking Phase 1 complete, invoke `superpowers:verification-before-completion` and run the full Definition of Done checklist above. Capture any non-obvious fixes encountered into `.claude/known_issues.md`.
