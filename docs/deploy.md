# LoopGuard Deploy + Register Playbook

Step-by-step to take LoopGuard from a fresh repo to a registered MCP server in the
Prompt Opinion Marketplace.

## 0. Prerequisites

- A GitHub account with read access to `ankitlade12/loopguard`.
- A Render.com account (free tier is enough — no credit card required).
- A Prompt Opinion account at `https://app.promptopinion.ai`.
- An Anthropic API key (`sk-ant-...`) for the obligation extractor.

## 1. Deploy to Render

1. Sign in to [Render](https://dashboard.render.com).
2. Click **New +** → **Blueprint**.
3. Connect the GitHub repo `ankitlade12/loopguard`.
4. Render reads `render.yaml` and shows the planned `loopguard` web service. Click **Apply**.
5. Wait for the first deploy (≈ 3–5 min). The build command runs `uv sync --extra dev`; the
   start command is `uvicorn backend.app:app --host 0.0.0.0 --port $PORT`.
6. After the deploy lands, go to the service's **Environment** tab and:
   - Copy the auto-generated value of `LOOPGUARD_API_KEY` (Render's dashboard reveals it).
   - Paste your `ANTHROPIC_API_KEY` into the placeholder Render created.
   - Save — Render redeploys automatically.

## 2. Verify the deploy

```bash
SERVICE_URL=https://loopguard-<hash>.onrender.com   # your actual URL
LOOPGUARD_API_KEY=<value-from-step-1.6>

# Health check (no auth required — used by Render's health probe + uptime pings)
curl -fsS $SERVICE_URL/health | jq .
# Expect: {"status":"ok","version":"0.1.0","env":"prod","mcp_auth":"configured"}

# MCP initialize handshake — the SHARP capability must appear in the response
curl -sL -X POST $SERVICE_URL/mcp \
  -H "Content-Type: application/json" \
  -H "Accept: application/json,text/event-stream" \
  -H "X-LoopGuard-API-Key: $LOOPGUARD_API_KEY" \
  -d '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-06-18","capabilities":{},"clientInfo":{"name":"smoketest","version":"1.0"}}}'
# Expect: a `data:` event whose JSON includes
#   "experimental":{"ai.promptopinion/fhir-context":{"scopes":{"patient/*.read":{"required":true}}}}
```

If both checks succeed, the server is live and SHARP-compliant.

## 3. Register in Prompt Opinion Marketplace Studio

1. Open [`https://app.promptopinion.ai`](https://app.promptopinion.ai).
2. Sidebar → **Marketplace Studio** → **MCP Servers** → **Click here to add an MCP server**.
3. Fill the form:

| Field                | Value                                              |
| -------------------- | -------------------------------------------------- |
| Friendly Name        | `LoopGuard`                                        |
| Endpoint             | `https://loopguard-<hash>.onrender.com/mcp`        |
| Transport Type       | **Streamable HTTP**                                |
| Authentication Type  | **API Key**                                        |
| API Key Header Name  | `X-LoopGuard-API-Key`                              |
| API Key Header Value | (paste `LOOPGUARD_API_KEY` from step 1.6)          |

4. Click **Continue**. Prompt Opinion runs an `initialize` call to discover the tool list.
5. If registration succeeds, LoopGuard appears in the MCP Servers list with the seven tools
   (`create_handoff_contract`, `check_loop_status`, `find_missing_closure_events`,
   `escalate_open_loop`, `generate_loop_audit_receipt`, `list_open_loops_for_patient`,
   `get_contract_history`).

## 4. Smoke-test from inside Prompt Opinion

1. Sidebar → **Solutions** → **Patient Data** → create a synthetic patient if you don't
   already have one.
2. Solutions → **Agents** → enable the **General Chat Agent** (or any agent that has access
   to MCP tools).
3. Start a conversation and prompt:
   > Use the LoopGuard create_handoff_contract tool to register a contract for: "Suspicious
   > pulmonary nodule on CT chest. Pulmonology follow-up recommended within 14 days." Then
   > call check_loop_status with bundle="open" and as_of_days_after_creation=21.
4. The agent should call both LoopGuard tools and report:
   - A new HandoffContract with `obligation.expected_specialty == "pulmonology"` and
     `due_in_days == 14`.
   - `loop_status: "open_risk"` with `risk_level: "high"` and missing Appointment / Communication.

If you see those, **Stage One Technical Qualification gate is passed** — the project is
"discoverable and invokable within the Prompt Opinion platform."

## 5. Keep the demo warm before recording

Render's free tier sleeps a service after 15 minutes idle — first request after a sleep
takes 30–60s while the container boots. To avoid that during a demo:

- Manually `curl $SERVICE_URL/health` 1–2 minutes before recording.
- Or: set up a free [UptimeRobot](https://uptimerobot.com) HTTP monitor pinging
  `/health` every 5 minutes. (Don't ping more often — Render will throttle.)

## Troubleshooting

| Symptom                                                 | Likely cause                                                                 | Fix                                                                                 |
| ------------------------------------------------------- | ---------------------------------------------------------------------------- | ----------------------------------------------------------------------------------- |
| `/mcp` returns 401                                      | Missing or wrong `X-LoopGuard-API-Key`                                       | Re-paste the value from Render's dashboard.                                          |
| Marketplace Studio rejects the URL                      | Endpoint path is wrong                                                       | Make sure it ends in `/mcp` (the SDK serves Streamable HTTP at that path).           |
| `initialize` response has no `ai.promptopinion/...`     | SHARP capability injection failed                                            | Run `uv run pytest backend/tests/test_sharp_capability.py -v` locally to verify.     |
| Tools call returns "No LLM provider configured"          | `ANTHROPIC_API_KEY` not set on Render                                        | Add it under the service's Environment tab and redeploy.                            |
| First request after idle takes 60s                      | Render free-tier cold start                                                  | Ping `/health` to warm the container; consider UptimeRobot.                          |
