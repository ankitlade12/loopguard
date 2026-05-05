# Phase 2 — Obligation Extractor + Deterministic Closure Checker + Audit Receipt

> **For agentic workers:** REQUIRED SUB-SKILL: `superpowers:test-driven-development` for the closure checker and the extractor (both have golden cases that must pass before any production wiring). Use `superpowers:verification-before-completion` before claiming any task complete.

**Goal:** Replace the Phase 1 keyword-matching stub in `POST /api/contracts` with a real LLM-backed obligation extractor, replace the hard-coded closure checker stub with deterministic rules over `contract.closure_conditions`, and surface an audit receipt at `GET /api/contracts/{id}/audit-receipt`. After Phase 2 the demo's red-to-green moment runs entirely on real components — no hard-coded contract IDs, no keyword sniffing.

**Out of scope for this phase:** MCP server exposure (Phase 5), A2A agent simulation (Phase 6), the Streamlit dashboard's live wiring (Phase 7), the Devpost video (Phase 8). The dashboard stays as the Phase 1 layout placeholder.

**Architecture:** The route handler calls the extractor (LLM, mockable) → store the contract → on `GET …/status` the route calls the deterministic closure checker (bundle + contract.closure_conditions) → on `GET …/audit-receipt` the route assembles the AuditReceipt from contract + latest_status + escalation flag. No conditional branching on contract_id. No keyword detection.

**Tech stack additions:** `anthropic` Python SDK (or fall back to `google-generativeai` if `GEMINI_API_KEY` is set instead). Test mocks via `pytest-mock` style using a local `LLMClient` protocol, no monkeypatching required.

---

## Starting State (Phase 1 complete)

- 22 Pydantic models + 32 passing tests
- `backend/contracts/checker.py` — stub returning hard-coded results based on `contract_id` substrings
- `backend/contracts/extractor.py` — stub raising `NotImplementedError`
- `backend/routes/contracts.py` — `_is_canonical_demo_recommendation` keyword sniffer + `_build_canonical_contract` hardcoded shape
- Two synthetic FHIR bundles (open, closed) with HTEST tags

---

## File Structure (after Phase 2 completes)

```
backend/
├── contracts/
│   ├── checker.py                  ← REWRITE — deterministic rules over closure_conditions
│   ├── extractor.py                ← REWRITE — LLM call + Pydantic validation + retry
│   ├── audit_receipt.py            ← NEW — build AuditReceipt from contract + ClosureCheckResult
│   ├── llm_client.py               ← NEW — typed thin wrapper over Anthropic SDK (or Gemini)
│   ├── prompts/
│   │   ├── __init__.py
│   │   └── obligation_extraction.py ← NEW — system prompt + few-shot examples
│   └── …
├── routes/
│   ├── contracts.py                ← REWIRE — call extractor, no keyword logic
│   ├── audit_receipt.py            ← NEW — GET /api/contracts/{id}/audit-receipt
│   └── …
├── fhir/
│   └── synthetic_bundles/
│       └── partially_closed_bundle.json ← NEW — Appointment exists, no Communication
└── tests/
    ├── test_closure_checker.py     ← NEW — golden cases per rule table
    ├── test_extractor.py           ← NEW — mocked LLM + schema-validation cases
    ├── test_audit_receipt.py       ← NEW — receipt assembly
    ├── fixtures/
    │   └── extractor_transcripts/   ← NEW — recorded LLM responses
    │       ├── lung_nodule_recommendation.json
    │       ├── critical_lab_value.json
    │       └── discharge_followup.json
    └── …
```

---

## Task 1: Rewrite the deterministic closure checker

**Files:**
- Rewrite: `backend/contracts/checker.py`
- Add: `backend/fhir/synthetic_bundles/partially_closed_bundle.json` (Appointment exists, no Communication, no Task)

- [ ] **Step 1: Add `partially_closed_bundle.json`** — same as the closed-loop bundle but **without** `Communication` and **without** `Task`. This exercises the `open_pending` case (some closure conditions met, others not).

- [ ] **Step 2: Implement `check_loop_status(contract: HandoffContract, bundle: dict) -> ClosureCheckResult`** in `backend/contracts/checker.py` that:

  1. **Resolves required resources** — for each `ClosureCondition` in `contract.closure_conditions`, find resources in `bundle` matching `condition.resource`. Use `FHIRBundleReader.find_resources`.
  2. **Evaluates each condition** — for Phase 2, support these criteria patterns:
     - `"Appointment specialty equals X and status is booked"` → match by `specialty[].text == X` AND `status == "booked"`
     - `"Patient contacted about follow-up plan"` → any `Communication` with `status == "completed"`
     - `"Task assigned"` → any `Task` with `status` in `{"requested", "accepted", "in-progress", "completed"}`
     - `"Lab reviewed"` → any `Observation` with `status == "final"` referencing the trigger
     For unknown criteria text, fall back to "any resource of `condition.resource` exists".
  3. **Computes `days_open`** — `(now - contract.created_at).days`. Negative values clamped to 0.
  4. **Computes `loop_status`**:
     - All conditions met → `closed`
     - Any condition met AND not overdue → `open_pending`
     - No conditions met OR overdue with missing conditions → `open_risk`
     - Overdue threshold: `days_open > contract.obligation.due_in_days`
  5. **Computes `risk_level`** per the transparent rule table from `LoopGuard_Project_Idea.md` §628 ("Risk Scoring Logic"):
     - High: abnormal imaging finding + overdue + no Appointment, OR critical lab + overdue
     - Medium: overdue + some conditions met, OR high-risk trigger + within window
     - Low: closed status, all conditions met
  6. **Returns** `ClosureCheckResult` with `loop_status`, `days_open`, `missing_events` (per failed condition, human-readable), `closure_evidence` (FHIR refs of matched resources), `risk_level`, `risk_reasons`, `checked_at`.

- [ ] **Step 3: Update `backend/routes/status.py`** to pass the full `HandoffContract` (not just `contract_id`) to `check_loop_status`.

- [ ] **Step 4: Run** the existing route smoke tests — they must still pass. The hardcoded behavior (open bundle → open_risk for canonical contract) should now emerge from the rule engine, not from `contract_id` substring matching.

---

## Task 2: Closure checker golden tests

**Files:**
- Add: `backend/tests/test_closure_checker.py`

Following `superpowers:test-driven-development`: write the golden tests first (some will already pass thanks to Task 1, others will drive refinement).

- [ ] **Test 1: open-loop bundle + canonical contract → `open_risk`**, `days_open` matches expected, `missing_events` mentions Appointment AND Communication, `risk_level == "high"`.
- [ ] **Test 2: closed-loop bundle + canonical contract → `closed`**, `closure_evidence` contains both `Appointment/pulm-appointment-001` and `Communication/patient-message-001`, `risk_level == "low"`.
- [ ] **Test 3: partially-closed bundle (Appointment yes, Communication no) + canonical contract within window → `open_pending`**, `risk_level == "medium"` (or whatever the rule table says), `missing_events` mentions Communication only.
- [ ] **Test 4: partially-closed bundle + canonical contract OVERDUE → `open_risk`** (overdue overrides partial credit).
- [ ] **Test 5: closed-loop bundle + critical_lab_value contract → `closed`** (validates other ClinicalTriggerType values).
- [ ] **Test 6: contract with `due_in_days=0` → always overdue if any condition fails** (boundary case).
- [ ] **Test 7: empty bundle → `open_risk` with `closure_evidence == []`**.

- [ ] **Run** `uv run pytest -m unit backend/tests/test_closure_checker.py -v` — all green before moving on.

---

## Task 3: Audit receipt builder + route

**Files:**
- Add: `backend/contracts/audit_receipt.py`
- Add: `backend/routes/audit_receipt.py`
- Add: `backend/tests/test_audit_receipt.py`

- [ ] **Step 1: `audit_receipt.py`** — pure function `build_audit_receipt(contract: HandoffContract, status: ClosureCheckResult, escalated: bool) -> AuditReceipt` that fills `AuditReceipt` cleanly. No I/O.

- [ ] **Step 2: Track escalation in the contract store.** Extend `InMemoryContractStore` with an `escalation_flag: dict[str, bool]` and a `mark_escalated(contract_id)` method. Have `routes/escalate.py` call it after successful escalation.

- [ ] **Step 3: `routes/audit_receipt.py`** — `GET /api/contracts/{id}/audit-receipt` endpoint that:
  1. Looks up the contract (404 if missing)
  2. Looks up the latest `ClosureCheckResult` (if `None`, run the checker against the open bundle by default)
  3. Looks up the escalation flag
  4. Returns `build_audit_receipt(contract, status, escalated)`

- [ ] **Step 4: Wire** the new router in `backend/app.py`.

- [ ] **Step 5: Tests** — round-trip: contract created → status checked (open) → escalated → receipt shows `status="open_risk"`, `escalated=true`, `actual_closure=null`. Then load closed bundle, re-check, fetch receipt → `status="closed"`, `actual_closure` is a non-null FHIR ref.

---

## Task 4: LLM client wrapper

**Files:**
- Add: `backend/contracts/llm_client.py`
- Update: `pyproject.toml` (add `anthropic>=0.40.0`)
- Update: `backend/config.py` (no change to fields; just confirm `anthropic_api_key` and `gemini_api_key` are read)

- [ ] **Step 1: Add `anthropic>=0.40.0`** to `pyproject.toml` dependencies and run `uv sync --extra dev`.

- [ ] **Step 2: Define a `LLMClient` Protocol** in `llm_client.py`:

  ```python
  class LLMClient(Protocol):
      async def generate_json(
          self,
          *,
          system: str,
          user: str,
          schema_hint: dict[str, Any],
          temperature: float = 0.0,
          max_retries: int = 2,
      ) -> dict[str, Any]: ...
  ```

  Output is parsed JSON. The wrapper handles "model returned text instead of JSON" by retrying with stricter framing.

- [ ] **Step 3: Implement `AnthropicClient(LLMClient)`** that calls `messages.create` with `model=settings.llm_model`, returns the parsed JSON body, retries up to `max_retries` on JSON parse failure with a stricter retry prompt.

- [ ] **Step 4: Implement `MockLLMClient(LLMClient)`** that takes a `dict[str, dict]` of `cassette_name → response`. Used by tests via fixture.

- [ ] **Step 5: Module-level `get_llm_client()`** factory — picks Anthropic if `ANTHROPIC_API_KEY` is set, otherwise raises a clear `RuntimeError("No LLM provider configured. Set ANTHROPIC_API_KEY or GEMINI_API_KEY in .env")`. Tests inject `MockLLMClient` directly.

---

## Task 5: Obligation extractor

**Files:**
- Add: `backend/contracts/prompts/__init__.py`
- Add: `backend/contracts/prompts/obligation_extraction.py`
- Rewrite: `backend/contracts/extractor.py`

- [ ] **Step 1: `prompts/obligation_extraction.py`** — exports two strings:
  - `SYSTEM_PROMPT`: "You are LoopGuard's obligation extractor. Convert a free-text clinical recommendation into a structured Handoff Contract obligation. Output ONLY valid JSON matching the schema. Use synthetic-data framing — no diagnostic authority."
  - `FEW_SHOT_EXAMPLES`: list of three exemplars in `LoopGuard_Project_Idea.md` style — lung nodule (specialist follow-up), critical lab value (lab review), discharge with cardiology referral (specialist follow-up).

- [ ] **Step 2: Define `ExtractedObligation` Pydantic model** (in `extractor.py`) — same shape as `ClinicalTrigger + Obligation + ClosureConditions + EscalationPlan`, but extracted as a flat structure the LLM can produce. Then a `to_handoff_contract(extracted, *, contract_id, patient_id, source_agent, evidence_refs) -> HandoffContract` builder.

- [ ] **Step 3: `extract_obligation(recommendation: str, *, patient_id, source_agent, evidence_refs, llm: LLMClient | None = None) -> HandoffContract`**:
  1. If `llm is None`, call `get_llm_client()`.
  2. Build the user message: `"Recommendation: {recommendation}\nPatient: {patient_id}\nSource agent: {source_agent}\nEvidence refs: {evidence_refs}"`.
  3. Call `llm.generate_json(system=SYSTEM_PROMPT, user=..., schema_hint=ExtractedObligation.model_json_schema(), temperature=0.0)`.
  4. Validate against `ExtractedObligation`. On `ValidationError`, retry once with a stricter user message including the validation error.
  5. Convert to `HandoffContract` via `to_handoff_contract`.
  6. `contract_id` = generated as `loop-contract-<6-digit hex from uuid4>`.

- [ ] **Step 4: Failure modes**:
  - LLM returns invalid JSON twice → raise `ExtractorError` with the partial response.
  - LLM returns valid JSON failing Pydantic validation twice → raise `ExtractorError`.
  - LLM client raises HTTP error → propagate (route handler returns 502).

---

## Task 6: Extractor tests with recorded transcripts

**Files:**
- Add: `backend/tests/test_extractor.py`
- Add: `backend/tests/fixtures/extractor_transcripts/lung_nodule_recommendation.json`
- Add: `backend/tests/fixtures/extractor_transcripts/critical_lab_value.json`
- Add: `backend/tests/fixtures/extractor_transcripts/discharge_followup.json`
- Add: `backend/tests/fixtures/extractor_transcripts/invalid_then_valid.json` (cassette demonstrating retry)

- [ ] **Test 1 (`@pytest.mark.contract`)**: Mock LLM returns the recorded `lung_nodule_recommendation.json` → extractor produces `HandoffContract` with `obligation.type == "specialist_follow_up"`, `expected_specialty == "pulmonology"`, `due_in_days == 14`, `escalation.risk_level_if_overdue == "high"`.

- [ ] **Test 2 (`@pytest.mark.contract`)**: Mock LLM returns `critical_lab_value.json` → contract with `clinical_trigger.type == "critical_lab_value"`, `obligation.type == "lab_review"`.

- [ ] **Test 3 (`@pytest.mark.contract`)**: Mock LLM returns `discharge_followup.json` → contract with `obligation.type == "specialist_follow_up"`, `due_in_days <= 7`.

- [ ] **Test 4 (`@pytest.mark.contract`)**: Mock LLM returns invalid JSON on first call, valid on retry → extractor succeeds; mock client called twice.

- [ ] **Test 5 (`@pytest.mark.unit`)**: `to_handoff_contract` builder round-trips an `ExtractedObligation` into a `HandoffContract` without losing fields.

- [ ] **Test 6 (`@pytest.mark.unit`)**: `get_llm_client()` raises `RuntimeError` when no key is set in `Settings()`.

- [ ] **Run** `uv run pytest -m "unit or contract" backend/tests/test_extractor.py -v` — all green.

---

## Task 7: Wire extractor into POST /api/contracts

**Files:**
- Rewrite: `backend/routes/contracts.py` (delete `_is_canonical_demo_recommendation`, `_build_canonical_contract`, `_build_stub_contract`)

- [ ] **Step 1: Replace** the route body with:

  ```python
  @router.post("", response_model=HandoffContract, status_code=201)
  async def create_contract(req: CreateContractRequest) -> HandoffContract:
      try:
          contract = await extract_obligation(
              recommendation=req.recommendation,
              patient_id=req.patient_id,
              source_agent=req.source_agent,
              evidence_refs=req.evidence_refs,
          )
      except ExtractorError as exc:
          raise HTTPException(status_code=422, detail=str(exc)) from exc
      contract_store.create(contract)
      return contract
  ```

- [ ] **Step 2: Update `test_routes_smoke.py`** to inject a `MockLLMClient` via a fixture (or use `dependency_overrides` on FastAPI). The mocked extractor returns a fixed contract per recommendation keyword; tests stay deterministic and offline.

- [ ] **Step 3: Run** the full test suite — all 32+ existing tests + new ones must pass.

---

## Task 8: Sample contract docs

**Files:**
- Add: `docs/sample-handoff-contract.md`

- [ ] **Step 1: Write** an annotated walk-through:
  - The lung-nodule recommendation as the LLM saw it
  - The extracted `HandoffContract` JSON (verbatim)
  - The closed-loop FHIR bundle's matching resources
  - The `ClosureCheckResult` for both bundles
  - The final `AuditReceipt` for the closed case
  - One paragraph on why the AI is necessary (couldn't be done by regex) — the AI Factor evidence

---

## Phase 2 Definition of Done

- [ ] `uv run pytest` runs unit + integration + contract tiers green (target: 50+ tests)
- [ ] `make dev` starts the FastAPI server; `POST /api/contracts` with a recommendation that's *not* the lung-nodule string still produces a valid HandoffContract via the LLM (when `ANTHROPIC_API_KEY` is set) or fails clearly with a typed 422
- [ ] The hardcoded `_is_canonical_demo_recommendation` keyword logic is **gone**
- [ ] The hardcoded `contract_id == "loop-contract-001"` logic in the closure checker is **gone**
- [ ] `GET /api/contracts/{id}/audit-receipt` round-trips for both open and closed bundles
- [ ] `partially_closed_bundle.json` exists and exercises the `open_pending` branch in the checker
- [ ] `LoopGuard_Project_Idea.md` is unmodified (verify with `git status`)
- [ ] No `Co-Authored-By: Claude` trailer in any commit

## Verification

Before marking Phase 2 complete, invoke `superpowers:verification-before-completion` and run the full Definition of Done checklist. Capture any non-obvious fixes encountered into `.claude/known_issues.md`.
