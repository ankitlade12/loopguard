# Phase 5 — SHARP-on-MCP Server + Render Deployment + Marketplace Registration

> **Required sub-skills:** `superpowers:test-driven-development` for the new MCP tool wrappers (write tests against an in-process MCP client first); `superpowers:verification-before-completion` before claiming the live registration works.

**Goal:** Wrap LoopGuard's business logic (already exercised by the REST routes from Phase 1+2) as an MCP server reachable over **Streamable HTTP** at `https://loopguard-<hash>.onrender.com/mcp`, register the URL in **Prompt Opinion → Marketplace Studio → MCP Servers**, and pass the platform's "discoverable + invokable" qualification gate. After Phase 5, any agent inside Prompt Opinion can call LoopGuard's five tools.

**Out of scope for this phase:** A2A agent simulation (Phase 6), Streamlit dashboard wiring (Phase 7), demo video + Devpost write-up (Phase 8).

**Marketplace Studio form (confirmed 2026-05-05):**

| Field | Our value |
|---|---|
| Friendly Name | `LoopGuard` |
| Endpoint | `https://loopguard-<hash>.onrender.com/mcp` |
| Transport Type | **Streamable HTTP** |
| Authentication Type | **API Key** (custom header) |
| API Key Header Name | `X-LoopGuard-API-Key` |
| API Key Header Value | secret generated at deploy time, set on Render as `LOOPGUARD_API_KEY` env var |

**SHARP-on-MCP compliance** (per `https://sharponmcp.com` + `https://docs.promptopinion.ai/fhir-context/mcp-fhir-context`):

1. `initialize` response declares capability **`ai.promptopinion/fhir-context`** with a `scopes` object listing the FHIR scopes we need:
   ```json
   {
     "capabilities": {
       "ai.promptopinion/fhir-context": {
         "scopes": {
           "patient/*.read": {"required": true}
         }
       }
     }
   }
   ```
2. Tool calls arrive with HTTP headers Prompt Opinion injects: `X-FHIR-Server-URL`, `X-FHIR-Access-Token`, `X-Patient-ID`. We read them, log them at INFO, and pass them through to tool handlers (so a future phase could swap the synthetic bundles for live FHIR calls).
3. For the demo, the tools continue to read from `backend/fhir/synthetic_bundles/` — the FHIR headers are recorded in audit receipts as proof of SHARP compliance, but actual reads stay on synthetic data. **No real PHI ever flows through.**

**Tech stack additions:**
- `mcp>=1.0.0` (the official Python MCP SDK) — provides `FastMCP` and `streamable_http_app()` for ASGI mounting
- One new Render service (`loopguard-mcp-server`) — Python web service, free tier, deploys from GitHub on push to `main`

---

## Starting State (after Phase 1 + 2)

- Working FastAPI app at `backend/app.py` with REST routes (`/api/contracts`, `/api/contracts/{id}/status`, `/api/contracts/{id}/escalate`, `/api/contracts/{id}/audit-receipt`)
- LLM-backed obligation extractor (`backend/contracts/extractor.py`)
- Deterministic closure checker (`backend/contracts/checker.py`)
- Audit-receipt builder (`backend/contracts/audit_receipt.py`)
- 65 passing tests, mypy strict + ruff clean
- Repo at `https://github.com/ankitlade12/loopguard` (private)

---

## File Structure (after Phase 5 completes)

```
agents_assemble/
├── backend/
│   ├── mcp/
│   │   ├── server.py                    ← NEW — FastMCP server with the five LoopGuard tools
│   │   ├── auth.py                      ← NEW — API-key middleware
│   │   ├── fhir_headers.py              ← NEW — parse + log X-FHIR-* headers
│   │   └── sharp_capability.py          ← NEW — ai.promptopinion/fhir-context declaration
│   ├── app.py                           ← MOUNT MCP at /mcp + add /health
│   ├── config.py                        ← ADD loopguard_api_key field
│   └── tests/
│       ├── test_mcp_server.py           ← NEW — exercise tools via in-process MCP client
│       ├── test_mcp_auth.py             ← NEW — auth middleware
│       └── test_sharp_capability.py     ← NEW — initialize response shape
├── render.yaml                          ← NEW — Render service config
└── docs/
    └── deploy.md                        ← NEW — short deploy + register playbook
```

---

## Task 1: Add MCP SDK dependency

- [ ] Add `mcp>=1.0.0` to `pyproject.toml` `[project] dependencies`
- [ ] `uv sync --extra dev` and confirm `uv run python -c "from mcp.server.fastmcp import FastMCP"` succeeds
- [ ] Add `LOOPGUARD_API_KEY=` placeholder to `.env.example`
- [ ] Add `loopguard_api_key: str | None = None` to `backend/config.py` `Settings`

---

## Task 2: SHARP capability declaration

**Files:** `backend/mcp/sharp_capability.py`

- [ ] Define a `SHARP_CAPABILITY` dict matching the spec:
  ```python
  SHARP_CAPABILITY = {
      "ai.promptopinion/fhir-context": {
          "scopes": {
              "patient/*.read": {"required": True},
          }
      }
  }
  ```
- [ ] Export a helper `inject_sharp_capability(server: FastMCP) -> None` that hooks into the SDK's capability advertisement (exact API depends on SDK version — read `from mcp.server.fastmcp import FastMCP` and follow its `capabilities` extension hook, or override the `initialize` handler if needed).
- [ ] Test: a unit test that hits the in-process server's initialize response and asserts the `ai.promptopinion/fhir-context.scopes["patient/*.read"].required == True`.

---

## Task 3: FHIR-header awareness

**Files:** `backend/mcp/fhir_headers.py`

- [ ] Define `FhirContext` Pydantic model:
  - `server_url: str | None`
  - `access_token: str | None` (write-only, never logged or persisted)
  - `patient_id: str | None`
  - `refresh_token: str | None`
  - `refresh_url: str | None`
- [ ] `parse_fhir_headers(headers: Mapping[str, str]) -> FhirContext` reads `X-FHIR-Server-URL`, `X-FHIR-Access-Token`, `X-Patient-ID`, `X-FHIR-Refresh-Token`, `X-FHIR-Refresh-Url`.
- [ ] Log presence (not value) of each header at INFO. Do NOT log access tokens.
- [ ] Plumb the parsed context into each MCP tool handler. For Phase 5 we just record it onto the `AuditReceipt` (as evidence of SHARP compliance); a later phase can use it to call live FHIR.

---

## Task 4: API-key auth middleware

**Files:** `backend/mcp/auth.py`

- [ ] FastAPI middleware applied only to paths starting with `/mcp` (other routes — `/health`, `/api/contracts/*` — stay open for our own dashboard / tests).
- [ ] If `settings.loopguard_api_key` is set: require the request to include the matching `X-LoopGuard-API-Key` header. Return `401` on mismatch with body `{"detail": "Invalid or missing X-LoopGuard-API-Key"}`.
- [ ] If `settings.loopguard_api_key` is `None` (local dev): allow all requests but log a WARNING.
- [ ] Test: missing header → 401; wrong header → 401; correct header → passthrough; unset key → passthrough with warning.

---

## Task 5: The five MCP tools

**Files:** `backend/mcp/server.py`

The server exposes FastMCP-decorated tools that wrap existing business logic. Each tool takes the FHIR context as a typed argument so Prompt Opinion's headers flow into the tool body. Each tool returns a Pydantic-validated response.

- [ ] **`create_handoff_contract`** — input: `recommendation`, `patient_id`, `source_agent`, `evidence_refs`. Calls `extract_obligation(...)`. Stores via `contract_store`. Returns the `HandoffContract`.

- [ ] **`check_loop_status`** — input: `contract_id`, `bundle_name` (one of `open`/`closed`/`partial`), optional `as_of_days_after_creation`. Calls `check_loop_status(contract, bundle, now=...)`. Persists the latest result. Returns `ClosureCheckResult`.

- [ ] **`find_missing_closure_events`** — input: `contract_id`, `bundle_name`. Returns the `missing_events[]` portion of the latest closure check (a thin slice of `check_loop_status` for callers that want only the gap analysis).

- [ ] **`escalate_open_loop`** — input: `contract_id`, `risk_level`, `route_to`. Marks the contract escalated in the store. Returns `EscalateResponse`.

- [ ] **`generate_loop_audit_receipt`** — input: `contract_id`. Returns the `AuditReceipt` from the audit-receipt builder.

Each tool's docstring becomes its tool description in the MCP `tools/list` response — write them carefully, the model invoking the tool sees this text.

- [ ] Mount the FastMCP ASGI app at `/mcp` inside `backend/app.py`:
  ```python
  app.mount("/mcp", mcp_server.streamable_http_app())
  ```

---

## Task 6: Tests

**Files:** `backend/tests/test_mcp_server.py`, `backend/tests/test_mcp_auth.py`, `backend/tests/test_sharp_capability.py`

- [ ] **`test_sharp_capability.py`** (`@pytest.mark.unit`): in-process initialize → assert `ai.promptopinion/fhir-context.scopes["patient/*.read"].required is True`.
- [ ] **`test_mcp_auth.py`** (`@pytest.mark.integration`):
  - GET `/mcp/...` without `X-LoopGuard-API-Key` → 401 (when key is set)
  - With wrong key → 401
  - With correct key → 200 / 202 / 405 (whatever MCP returns for the GET)
  - With `loopguard_api_key=None` → passthrough + WARNING captured in caplog
- [ ] **`test_mcp_server.py`** (`@pytest.mark.integration`): use `mcp.client.Client` against an in-process Streamable HTTP server. For each of the five tools:
  - Call with valid input → expected typed response
  - Call with invalid input → MCP error envelope
- [ ] End-to-end MCP smoke test: `create_handoff_contract` → `check_loop_status (open + as_of=21)` → `escalate_open_loop` → `check_loop_status (closed)` → `generate_loop_audit_receipt` returns the closed receipt with `actual_closure` populated.

---

## Task 7: Render deployment

**Files:** `render.yaml`, `docs/deploy.md`, `.env.example` (LOOPGUARD_API_KEY placeholder)

- [ ] **`render.yaml`** (Render's Blueprint format):
  ```yaml
  services:
    - type: web
      name: loopguard
      env: python
      plan: free
      buildCommand: pip install uv && uv sync --extra dev
      startCommand: uv run uvicorn backend.app:app --host 0.0.0.0 --port $PORT
      envVars:
        - key: LOOPGUARD_API_KEY
          generateValue: true   # Render generates a strong secret; we read it back from the dashboard
        - key: ANTHROPIC_API_KEY
          sync: false           # we paste the user's key into the Render dashboard (never committed)
        - key: LLM_MODEL
          value: claude-opus-4-7
        - key: LOOPGUARD_ENV
          value: prod
        - key: LOG_LEVEL
          value: INFO
      healthCheckPath: /health
  ```
- [ ] **`docs/deploy.md`** — a short runbook:
  1. Connect GitHub repo on Render
  2. Apply the blueprint
  3. Read the auto-generated `LOOPGUARD_API_KEY` from Render dashboard
  4. Paste your `ANTHROPIC_API_KEY` into the dashboard
  5. Wait for first deploy
  6. Verify `curl https://<url>/health` returns 200
  7. In Marketplace Studio, paste:
     - Friendly Name: `LoopGuard`
     - Endpoint: `https://<url>/mcp`
     - Transport: Streamable HTTP
     - Auth: API Key
     - Header Name: `X-LoopGuard-API-Key`
     - Header Value: (the secret from step 3)
  8. Hit **Continue** → done.
- [ ] First deploy succeeds; `/health` returns 200; `/mcp` responds to a manual MCP `initialize` request via `curl`.

---

## Task 8: Marketplace Studio registration

(Manual user step, but I'll prepare a verification script.)

- [ ] User pastes the form fields (above table) and clicks Continue.
- [ ] User triggers a test call from inside Prompt Opinion (e.g. open the General Chat Agent or a fresh agent and ask it to call one of LoopGuard's tools by name).
- [ ] If Prompt Opinion shows the tool list, **Stage One Technical Qualification gate is passed** — the project is "discoverable and invokable within the Prompt Opinion platform."

---

## Phase 5 Definition of Done

- [ ] `uv run pytest` runs unit + integration + contract green (target: 75+ tests including new MCP coverage)
- [ ] `make dev` locally serves both `/api/contracts` (REST) and `/mcp` (MCP) on `:8000`
- [ ] `curl -X POST https://<render-url>/mcp -H "X-LoopGuard-API-Key: $KEY" -H "Content-Type: application/json" -d '<MCP initialize request>'` returns a valid initialize response **with the `ai.promptopinion/fhir-context` capability**
- [ ] LoopGuard appears in your Prompt Opinion org's MCP Servers list with status "active"
- [ ] At least one tool successfully invoked from inside Prompt Opinion (manual click or `tools/list` round-trip)
- [ ] No `Co-Authored-By: Claude` in any commit

## Verification

Invoke `superpowers:verification-before-completion` and walk the DoD above before marking Phase 5 complete. Capture any non-obvious issues into `.claude/known_issues.md`.
