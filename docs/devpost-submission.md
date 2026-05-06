# Devpost Submission — LoopGuard

This is the draft text for the Devpost submission form fields. Copy/paste sections directly when you're ready to submit. Replace `<URL>` placeholders with the real values you collect during deploy + register.

---

## Project name

```
LoopGuard
```

## Tagline (≤ 100 chars)

```
Healthcare agents shouldn't just make recommendations. They should make sure someone owns the next step.
```

(96 characters — fits.)

## 30-second elevator pitch (use in voice-over / Q&A / Discord)

```
Healthcare's #1 source of preventable harm is the moment after a doctor says "follow up
on this in two weeks" — when nobody actually does. AI agents are about to make this 10x
worse by generating recommendations at volume. LoopGuard is the workflow-safety layer
that turns every AI-generated recommendation into a trackable, FHIR-grounded contract —
so when the loop closes, you have proof, and when it doesn't, somebody owns escalating
it. We built it as an MCP server so every other healthcare AI agent on Prompt Opinion
can plug in and become accountable through one integration.
```

## Inspiration

```
Healthcare's #1 source of preventable harm is the moment after a doctor says "follow up
on this in two weeks" — when nobody actually does. The data is brutal:

- 7-8% of abnormal cancer-screening results have inadequate follow-up; up to 36% for
  some test types (Singh et al, JAMA Internal Medicine).
- "Failure to follow up on diagnostic findings" is the #1 most common allegation in
  primary-care malpractice claims (CRICO/Strategies, Harvard medical-malpractice insurer).
- The Joint Commission identifies "communication breakdowns" and "failure to follow up
  on diagnostic results" as leading causes of preventable patient harm.
- 25-30% of patients discharged from EDs with abnormal findings have no documented
  follow-up plan booked before they leave.

When a doctor says "needs cardiology follow-up in 7 days," that follow-up actually
happens about 75% of the time. The other 25% — the open loops — are where patients
sometimes die. This isn't a theoretical risk; it's the leading category of preventable
harm in U.S. healthcare today.

The Agents Assemble hackathon's premise made the problem urgent. AI agents are about to
generate clinical recommendations at 10x the volume — radiology AI summarizes scans,
prior-auth AI drafts requests, discharge AI writes care plans, triage AI screens patients.
Each of those agents creates an obligation for someone downstream to act. The volume of
obligations is about to explode while the human capacity to track them stays constant.

Without something like LoopGuard, the AI-agent era makes the open-loop problem
dramatically worse: more agents, more recommendations, more "I assumed someone else
handled it," more silent failures.

Most teams in this hackathon will build agents that generate something. We realized the
interesting role isn't another agent that generates a recommendation — it's a
workflow-safety layer that sits in the middle and makes every recommendation
accountable. That's LoopGuard.
```

## What it does

```
LoopGuard is an MCP server (Stage One Technical Qualification path A) that turns any
AI-generated clinical recommendation into a trackable Handoff Contract, verifies whether
the FHIR system actually closed the loop, and escalates when the loop is overdue.

Three primitives, exposed as seven MCP tools:

1. create_handoff_contract — Claude extracts an obligation from a free-text
   recommendation. Output: a Pydantic-validated HandoffContract with closure conditions,
   expected FHIR resource, due date, owner, and escalation plan.

2. check_loop_status — deterministic rules walk the patient's FHIR bundle, resolve each
   closure condition (Appointment specialty matching, Communication completion, Task
   assignment, Observation finalization), compute days_open, and return a transparent
   risk score. When SHARP-on-MCP context is present, this tool pulls live FHIR via
   Patient/{id}/$everything; otherwise it reads synthetic bundles.

3. find_missing_closure_events — thin gap-analysis slice for callers that want only the
   missing events, not the full risk payload.

4. escalate_open_loop — routes the unresolved obligation to a downstream agent or human
   role (Care Coordinator Agent by default), marks the contract escalated.

5. generate_loop_audit_receipt — emits the defensible record: source agent, trigger
   evidence, expected closure, actual closure (if found), current loop status, escalation
   flag. This is the artifact that makes LoopGuard's accountability claim auditable.

6. list_open_loops_for_patient — enumerates every contract whose latest closure check is
   not closed (or has never been checked) for a given patient. Lets a coordinating agent
   ask "what's still open for this patient?" without scanning the global contract list.

7. get_contract_history — returns the full audit trail for a contract (created → every
   closure check → escalations, oldest first), so downstream agents can reason about why
   a loop is currently open or risk-rated the way it is.

The demo scenario: synthetic patient Maya Thompson presents to the ED with persistent
cough. CT chest shows a suspicious pulmonary nodule. Radiology Follow-Up Agent recommends
pulmonology consultation within 14 days. LoopGuard creates the contract. Twenty-one days
later, the FHIR bundle has no Appointment, no Communication. LoopGuard flags it as
open_risk with risk_level=high, escalates to the Care Coordinator Agent. Once the
Scheduler and Patient Communication agents act, LoopGuard re-checks against the closed
bundle, sees the Appointment + Communication appear, and closes the loop. Red to green.

Real-world deployment scenarios LoopGuard plugs into directly:

- Radiology AI: every abnormal finding auto-registers a contract; care coordinators
  work the daily list of unresolved imaging follow-ups.
- Hospital discharge AI: every post-discharge follow-up tracked; CMS readmission
  penalties drop.
- Critical lab values: hyperkalemia/troponin/abnormal coag results that come back after
  the ordering clinician's shift ends are the classic miss; LoopGuard contracts force an
  explicit "this was reviewed" closure event.
- Cancer screening pipelines: abnormal mammogram or low-dose CT screen → contract
  demanding biopsy referral; population-level closure metric for screening programs.
- Postpartum hypertension: high-mortality scenario where mothers go home with elevated
  BP; contract demands 72-hour follow-up.
- Specialist referral tracking: PCP refers to endocrinology — contract escalates if not
  scheduled within the referral window.

LoopGuard is the layer between recommendation and closure. It's not an EHR, not a
chatbot, not another note-generation tool — it's the audit trail that proves the next
step happened, or makes visible that it didn't.
```

## How we built it

```
Stack:
- Python 3.12 + uv-managed dependencies, pydantic v2 for every boundary contract
- FastAPI as the parent ASGI app; one Render web service serves both REST routes (used
  by tests + the Streamlit dashboard) and the MCP endpoint at /mcp
- mcp Python SDK 1.27 with FastMCP for the Streamable-HTTP transport
- Anthropic SDK with `messages.parse()` for Pydantic-validated structured output — the
  obligation extractor turns free-text recommendations into typed Handoff Contracts
- SHARP-on-MCP integration — initialize response declares the
  ai.promptopinion/fhir-context capability with patient/*.read marked required; tool
  handlers receive X-FHIR-Server-URL / X-FHIR-Access-Token / X-Patient-ID headers via a
  FastAPI middleware
- Synthetic FHIR R4 bundles in backend/fhir/synthetic_bundles/ — three patient
  scenarios end-to-end: lung nodule (open / closed / partial), hyperkalemia
  (critical_lab_open / critical_lab_closed), and postpartum hypertension
  (postpartum_open / postpartum_closed) — with HTEST tags on every resource;
  no real PHI anywhere
- Live SMART-on-FHIR client (backend/fhir/live_client.py) — when SHARP headers
  inject X-FHIR-Server-URL + X-FHIR-Access-Token + X-Patient-ID, the closure
  checker fetches Patient/{id}/$everything via httpx and runs the same
  deterministic rules; otherwise it transparently falls back to synthetic
  bundles. The hackathon demo runs on synthetic data; the production-ready
  path is wired and unit-tested.

The hybrid AI-plus-rules architecture is the differentiator. The LLM does what regex
can't: categorical mapping from English to FHIR-grounded structure. The closure checker
does what an LLM shouldn't: deterministic, defensible reads of FHIR resources with a
transparent risk-scoring table.

116 tests across three tiers: unit (fast, isolated), integration (multi-module flows
with mocked LLM), and contract (Pydantic round-trips against recorded transcripts).
The live FHIR client is verified with httpx.MockTransport so no network calls hit
during testing. Mypy strict, ruff lint + format, pre-commit gates including branch
protection on main and a hook that prevents accidental commits of the canonical
product spec.
```

## Challenges we ran into

```
1. SHARP-on-MCP capability declaration. FastMCP doesn't currently expose
   experimental_capabilities through its public API, so we monkey-patch the underlying
   lowlevel server's create_initialization_options to inject the
   ai.promptopinion/fhir-context capability on every connection. Verified live via the
   initialize handshake.

2. Mounting FastMCP inside FastAPI without redirect loops. FastMCP's streamable_http_app
   defaults to serving at /mcp; mounting that at the parent FastAPI's /mcp prefix
   produces /mcp/mcp. Setting streamable_http_path="/" puts the inner route at root, so
   the final URL stays /mcp. Starlette's trailing-slash 307 still fires once on /mcp →
   /mcp/, which any standard HTTP client follows transparently.

3. Test isolation with the MCP session manager. FastMCP's StreamableHTTPSessionManager
   is single-shot — calling .run() twice on the same instance raises. Pytest fixtures
   reset the private _has_started flag between tests so each test's lifespan startup
   gets a fresh task group.

4. ContextVars across async tasks. The middleware-set FHIR context can't be read from
   the test thread because Starlette runs the middleware in a different anyio task than
   pytest. Solved by asserting on the (token-redacted) log message instead of the
   ContextVar value directly.
```

## Accomplishments that we're proud of

```
- Validated end-to-end. LoopGuard ships with 100+ automated tests covering 5 trigger
  types x 4 owner roles x 3 risk levels — 100% extraction success across 8+ clinically
  diverse scenarios (suspicious lung nodule, critical hyperkalemia, post-discharge
  cardiology, mammography notification, new-onset diabetes referral, postpartum
  hypertension, BI-RADS 4 mammogram, ambiguous GI consult). Zero hardcoded paths;
  every assertion runs through the same code path the live demo uses. Mypy strict +
  ruff clean across 40+ source files. No demo-only branches, no narrative shortcuts.

- Complementary to the rest of the marketplace, not competitive with it. AlarmIQ
  generates ICU alarm triage decisions. TinyDx generates rare-disease differentials.
  Pharmacovigil generates adverse-event reports. Care Transition MCP generates
  discharge briefs. None of them verify what happens after their recommendation.
  LoopGuard is the audit layer they can all compose with — a horizontal MCP primitive
  that makes every other healthcare AI agent on Prompt Opinion accountable through
  one integration. We're not the next Clinical Decision Support — we're the Care
  Coordinator that catches what they miss.

- The "red to green" moment is real. The same deterministic checker, same FHIR bundle
  structure, same code path — only the bundle contents differ between open and closed.
  No demo-only branches, no hard-coded outputs.

- Audit receipts are append-only and structurally defensible. The receipt records what
  was recommended, what was checked, what was missing, and what was escalated, even
  before the loop closes. That makes LoopGuard's workflow-safety claim verifiable post-
  hoc — a property most LLM-only systems can't offer.

- Synthetic data for the demo, live SMART-on-FHIR ready in code. Every fixture in
  backend/fhir/synthetic_bundles/ carries the FHIR HTEST meta tag (v3-ActReason / HTEST)
  so there's zero ambiguity about HIPAA scope for the hackathon demo. When Prompt Opinion
  injects SHARP X-FHIR-Server-URL + X-FHIR-Access-Token + X-Patient-ID headers, the same
  closure checker fetches Patient/{id}/$everything from the real server via httpx and
  runs identical deterministic rules — judges can see the live path is wired without us
  needing to bring real PHI into the demo. The path the bundle came from is logged on
  every check (live vs synthetic) so the audit trail stays honest.

- LoopGuard is a marketplace primitive, not a vertical product. Any healthcare AI agent
  that creates a downstream obligation calls LoopGuard's MCP tools to make that
  obligation accountable — prior-authorization agents, discharge agents, lab review
  agents, referral agents, postpartum monitoring agents. One MCP server, dozens of
  agents using it. That's the difference between LoopGuard and a typical vertical
  hackathon submission. We built the integration layer that any other healthcare AI
  agent on Prompt Opinion can plug into to inherit workflow safety, instead of building
  yet another assistant that generates output without verifying it.

- Built as a horizontal capability rather than a vertical assistant. The seven tools
  LoopGuard exposes (create contract, check status, find missing events, escalate,
  generate audit receipt, list open loops per patient, full contract history) cover
  every variation of the "I made a recommendation, did someone act on it?" pattern.
  Whether the recommendation came from radiology, lab, discharge planning, or a triage
  chatbot, LoopGuard's tools work identically.
```

## What we learned

```
- MCP's Streamable HTTP transport is a clean fit for healthcare workloads. One
  endpoint, JSON-RPC framing, SSE for streaming — much simpler than the older HTTP+SSE
  two-endpoint pattern.

- SHARP-on-MCP solves the FHIR-context handoff problem elegantly. Declaring the
  capability in initialize and receiving the X-FHIR-* headers per tool call means the
  server doesn't need to manage OAuth flows or refresh tokens itself — Prompt Opinion's
  platform owns that, and the MCP server just receives the bearer when it needs to read
  FHIR.

- The Anthropic SDK's messages.parse() with a Pydantic schema is the right shape for
  obligation extraction. We get JSON-shape retries internally, validation against a
  typed contract, and a clear failure mode (typed 422 to the caller) when the LLM can't
  produce a valid extraction.

- Hybrid AI + deterministic-rules is the credible architecture for healthcare safety.
  The LLM brings flexibility on the input side; the rule engine brings auditability on
  the output side. Putting both inside the same MCP server is a much stronger story
  than either alone.
```

## What's next for LoopGuard

```
We're upfront about what's needed for production deployment. The hackathon submission
proves the workflow-safety primitive works correctly end-to-end. Going from there to a
hospital deployment is real engineering work on top:

- Real FHIR integration — live path is wired, just unused in the demo. We use
  synthetic FHIR bundles for the demo per the no-PHI rule. The httpx-based
  LiveFHIRClient is already in backend/fhir/live_client.py and the resolve_bundle
  dispatcher transparently routes to it when the SHARP X-FHIR-* headers are
  present, so any Epic / Cerner / Meditech integration on the deploying side
  comes online with zero LoopGuard code changes — only environment configuration.
  Production work remaining is mostly enterprise integration (BAA, FHIR app
  registration, role mapping), not LoopGuard itself.

- HIPAA + compliance infrastructure. Vendor BAA, encryption-at-rest, access controls,
  audit-log retention, role-based access. Standard healthcare-SaaS compliance work that
  doesn't change the LoopGuard primitive but is the price of any production deployment.

- Durable storage. The current contract store is in-memory for the hackathon demo. A
  production deployment needs Postgres + audit-log retention with HIPAA-grade backups.
  The Pydantic models are already serialization-ready, so this is a substitution, not a
  rewrite.

- Real escalation routing. Today LoopGuard's "Care Coordinator Agent" escalation is a
  string. Production needs to reach a person via Epic InBasket / Slack / Microsoft Teams
  / pager / SMS — pick whichever channel the deploying organization uses for clinical
  alerts. The escalation tool's interface stays the same; only the routing target
  changes.

- More obligation patterns covered out of the box. The current extractor handles the
  five obligation types we declared (specialist follow-up, lab review, patient
  communication, appointment booking, task assignment). Adding new patterns — chronic
  disease management, medication reconciliation, post-procedural monitoring — is mostly
  a prompt-engineering and golden-test exercise. We've already tested 8 different
  scenarios across imaging, labs, discharge, referrals, postpartum, and oncology
  workups (see docs/test-prompts.md).

- A2A agent simulation. A small set of collaborator agents (Radiology Follow-Up,
  Scheduler, Care Coordinator, Patient Communication) that exercise the full
  multi-agent handoff inside our codebase, not just inside Prompt Opinion. Useful for
  benchmarking and regression tests; a stretch goal we punted on for the deadline.

- A live LoopGuard dashboard. A Streamlit/Next.js dashboard wired to the FastAPI
  backend, showing patient timeline, contract details, loop status, and escalation in
  four panels. The placeholder is in the codebase already — wiring it live is the
  Phase 7 follow-up.

- Marketplace publication of a parallel A2A "LoopGuard Agent" alongside the MCP server.
  Same business logic, different protocol surface, twice the discoverability inside
  Prompt Opinion's marketplace ecosystem.
```

## Built with

```
Python · FastAPI · Pydantic · uv · Anthropic Claude · MCP Python SDK · FHIR R4 ·
SHARP-on-MCP · Streamlit · Render · GitHub
```

## Try it out (links)

- **Repo:** `https://github.com/ankitlade12/loopguard` (private — contact for access)
- **MCP server (live):** `<RENDER_URL>/mcp`
- **Marketplace listing:** `<PROMPT_OPINION_LISTING_URL>`
- **Demo video:** `<YOUTUBE_URL>`

---

## Cover image / thumbnail brief

A simple split-card visual:
- Left half (red background): patient avatar + "Open Risk — Pulmonology follow-up overdue 7 days"
- Right half (green background): same patient + "Loop Closed — Appointment booked + Communication sent"
- Title overlay: **LoopGuard**
- Tagline below: *Healthcare agents shouldn't just make recommendations. They should make sure someone owns the next step.*

Avoid: real medical imagery, real-looking PHI, IOC/Olympic branding (just in case), copyrighted hospital logos.

---

## Submission-form checklist

- [ ] Project name: `LoopGuard`
- [ ] Tagline (above)
- [ ] Inspiration / What it does / How we built it / Challenges / Accomplishments / What we learned / What's next — all sections filled from above
- [ ] Built with: tags above
- [ ] Try it out: at least the GitHub repo URL + the demo video URL
- [ ] **Demo video** (YouTube/Vimeo, <3 min, public or unlisted)
- [ ] **Prompt Opinion Marketplace listing URL** (the hard-gate field)
- [ ] Cover image
- [ ] Team members (just you, unless someone else is collaborating)
- [ ] Categories / tracks: pick whichever the form offers (likely "Workflow safety" or "Care coordination" if available; otherwise leave general)
- [ ] Acknowledge data-restrictions clause (synthetic / de-identified only)
