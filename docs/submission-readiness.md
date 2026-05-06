# Submission Readiness — Edge Cases & Pre-Recording Checklist

The single source of truth for everything that could trip the submission. Walk through each section before recording the demo and again before clicking Submit on Devpost.

---

## 1. Live infrastructure verification

**Run this 5-15 minutes before recording the demo.** It catches every server-side issue in 30 seconds.

```bash
# From the repo root, with .env populated
set -a; . ./.env; set +a

# 1a. /health — public, no auth
curl -fsS https://loopguard.onrender.com/health | python3 -m json.tool
# Expect: {"status":"ok","version":"0.1.0","env":"prod","mcp_auth":"configured"}

# 1b. SHARP capability — verifies the load-bearing rule integration
curl -sL -X POST https://loopguard.onrender.com/mcp \
  -H "Content-Type: application/json" \
  -H "Accept: application/json,text/event-stream" \
  -H "X-LoopGuard-API-Key: $LOOPGUARD_API_KEY" \
  -d '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-06-18","capabilities":{},"clientInfo":{"name":"check","version":"1.0"}}}' \
  | python3 -c "
import sys, json, re
m = re.search(r'data:\s*(\{.*\})', sys.stdin.read(), re.DOTALL)
parsed = json.loads(m.group(1))
ext = (parsed.get('result',{}).get('capabilities',{}).get('extensions') or {}).get('ai.promptopinion/fhir-context')
print('SHARP under capabilities.extensions:', 'YES' if ext else 'NO')
print('Scope count:', len(ext.get('scopes',[])) if ext else 0)
"
# Expect: SHARP under capabilities.extensions: YES; Scope count: 8

# 1c. Auth gate
curl -sL -o /dev/null -w "%{http_code}\n" -X POST https://loopguard.onrender.com/mcp \
  -H "Content-Type: application/json" -H "Accept: application/json,text/event-stream" \
  -H "X-LoopGuard-API-Key: deliberately-wrong" \
  -d '{"jsonrpc":"2.0","id":1,"method":"initialize"}'
# Expect: 401
```

If any of these fail, **don't record yet** — open Render dashboard → check service status + recent deploys.

---

## 2. Cold-start mitigation (the #1 demo killer)

Render free tier sleeps after **15 min idle**. First request after sleep takes **30-60 seconds** while the container wakes up. During the demo, that looks like a hung agent and Prompt Opinion's tool-call timeout fires.

**Rule: warm the server within 60 seconds of starting the recording.**

```bash
# Run TWICE. The first wakes Render; the second confirms warm state.
curl -fsS https://loopguard.onrender.com/health
curl -fsS https://loopguard.onrender.com/health
# The second one should return in <500ms.
```

**Optional but strongly recommended for demo day:** set up [UptimeRobot](https://uptimerobot.com) (free tier) on a 5-minute HTTP monitor pinging `/health`. Costs nothing, keeps Render warm 24/7, eliminates this entire class of failure.

If recording fails with a timeout mid-demo:
1. Stop the recording
2. Run the curl warm-up
3. In Prompt Opinion, refresh the page or start a new chat session (carries no state baggage)
4. Resume from the last clean cue

---

## 3. Demo flow timing budget (target 2:50 of a 3:00 cap)

Per the Devpost rule: **less than three minutes**.

| Beat | Cue | Wall-clock target | Notes |
|---|---|---|---|
| 0:00 – 0:20 | Hook + tagline | 20s | Voice-over over title card |
| 0:20 – 0:50 | Patient + recommendation | 30s | Show synthetic patient briefly |
| 0:50 – 1:20 | `create_handoff_contract` | 30s | First tool call — likely slowest, **pre-warm helps** |
| 1:20 – 1:55 | `check_loop_status` open=21d → 🔴 + escalate | 35s | Two tool calls back-to-back |
| 1:55 – 2:30 | `check_loop_status` closed → 🟢 + audit receipt | 35s | Two more tool calls |
| 2:30 – 2:50 | Why this matters | 20s | Voice-over, end card |
| 2:50 – 2:55 | Outro / fade to black | 5s | Buffer |

If the agent's reply is slow, you'll lose the budget. Two mitigations:
1. Pre-warm so the first call is fast
2. **Trim** the patient/recommendation segment if the recording is running long. The clinical setup can be 15s instead of 30s.

---

## 4. The canonical demo cues (paste-ready, plain English)

Use these exact strings in the chat. They are written as a clinician/coordinator would speak — the LoopGuard Demo Agent's LLM picks the right MCP tool. **We never name the tool in the prompt.** This is the AI Factor working visibly on screen.

```
[Cue 1 — create the contract]
Patient synthetic-patient-123 had a CT chest today showing a suspicious pulmonary nodule. Radiology recommends pulmonology follow-up within 14 days. Track this. Source agent: Radiology Follow-Up Agent. Evidence: DiagnosticReport/ct-chest-001.
```

```
[Cue 2 — open / red, day 21]
It's been 21 days since we logged the lung-nodule case. Has anything actually happened? Check against the open bundle.
```

```
[Cue 3 — patient queue (NEW tool — list_open_loops_for_patient)]
Show me everything still outstanding for synthetic-patient-123.
```

```
[Cue 4 — escalate]
Hand off the lung-nodule case to a care coordinator. High priority.
```

```
[Cue 5 — closed / green]
The pulmonology appointment got booked and the patient was contacted. Re-check the lung-nodule loop against the closed bundle.
```

```
[Cue 6 — chain of custody (NEW tool — get_contract_history)]
Walk me through everything that's happened with the lung-nodule contract — the full chain of custody.
```

```
[Cue 7 — audit receipt]
I need the formal audit record for the lung-nodule contract.
```

The contract id from cue 1 is auto-generated. The agent references it correctly across cues 2–7 because the chat session carries memory — you never need to copy/paste the UUID.

**For the canonical 3-min recording**, drop cues 3 and 6 if you're tight on time. Cues 1, 2, 4, 5, 7 are the original red→green five-tool path. Cues 3 and 6 add the two newer tools (patient queue + chain of custody) and bring the showcase to seven tools — strongly recommended for differentiation but they cost ~30 extra seconds of demo time.

---

## 5. What NOT to show on camera

These are reflexive mistakes during a screen recording. Cover or close before hitting record:

| Hide | Why |
|---|---|
| Render's Environment tab with secrets revealed | API keys would be visible |
| Marketplace Studio's "API Key Header Value" field unmasked | Same |
| Browser bookmarks bar with "loopguard render dashboard" links | Reveals the URL structure |
| Cmd+Tab between windows (especially terminal with `.env` open) | Easy to flash a secret accidentally |
| The `.env` file in your editor | Self-evident |
| Any git diff showing `.env` (it shouldn't be tracked, but verify) | Defense-in-depth |
| Notifications (Slack DMs, calendar, etc.) | Personal info / unprofessional |
| Multiple Prompt Opinion accounts / orgs in the dropdown | Confusing |
| Stack traces / 500 errors | If you see one, **stop recording**, fix, restart |

Recommended: full-screen the browser, use a clean browser profile or a guest window, and put your laptop in **Do Not Disturb** for the recording.

---

## 6. What to emphasize verbally (the AI-Factor + Synthetic-Data story)

Two things judges will look for that you should explicitly say in voice-over:

### Synthetic data — say it twice
> *"Maya Thompson is a synthetic patient. Every Appointment, Communication, Task, and Observation comes from a JSON file we wrote, tagged with FHIR's HTEST marker. LoopGuard never touches real PHI."*

This satisfies Rule #4 (no real PHI) AND scores points on Feasibility.

### AI Factor — make it obvious
> *"Behind the scenes, LoopGuard's MCP tool just called Anthropic Claude to extract the obligation from one English sentence. None of that structure was hard-coded. The LLM mapped 'pulmonology follow-up within 14 days' onto FHIR-grounded fields — `obligation.expected_specialty`, `due_in_days`, `risk_level_if_overdue`. This is what makes LoopGuard distinctively AI."*

This is the load-bearing answer to Judging Criterion #1 ("does the solution leverage Generative AI to address a challenge that traditional rule-based software cannot?").

---

## 7. Recording technical setup

| Setting | Value |
|---|---|
| Resolution | 1080p minimum, 1440p ideal |
| Frame rate | 30 fps fine |
| Audio | Headset/external mic preferred over laptop built-in |
| Background music | **None.** Hackathon rule forbids unlicensed music. Silence is fine. |
| Captions | Add subtitles to the voice-over (improves accessibility for skim-watching judges) |
| Recording tool | macOS QuickTime (⌘+Shift+5) or Loom (free tier) |
| Output format | MP4 / H.264 |
| Hosting | YouTube unlisted (acceptable per rules — public also fine) |

Quick filename convention: `LoopGuard-Demo-2026-05-XX.mp4`. Don't include the API key in the filename (laughs but real edge case).

---

## 8. Submission edge cases (Devpost form)

The Devpost submission form has fields you haven't drafted yet. Pre-decide these now so submission-day is just paste-and-click.

| Field | Ready value | Notes |
|---|---|---|
| Project name | `LoopGuard` | from `docs/devpost-submission.md` |
| Tagline (≤100 chars) | `Healthcare agents shouldn't just make recommendations. They should make sure someone owns the next step.` | 96 chars |
| Inspiration | (from devpost-submission.md) | |
| What it does | (from devpost-submission.md) | |
| How we built it | (from devpost-submission.md) | |
| Challenges | (from devpost-submission.md) | |
| Accomplishments | (from devpost-submission.md) | |
| What we learned | (from devpost-submission.md) | |
| What's next | (from devpost-submission.md) | |
| **Built with (tags)** | `python, fastapi, pydantic, anthropic, mcp, fhir, sharp-on-mcp, streamlit, render, github` | Required |
| **Try it out URL #1** | GitHub repo URL | See visibility decision below |
| **Try it out URL #2** | `https://loopguard.onrender.com/mcp` | The live MCP endpoint |
| **Try it out URL #3** | Marketplace Studio page (or screenshot) | The "Published" listing |
| Demo video URL | YouTube unlisted URL (filled at submit time) | Required |
| Cover image | (optional — see §10) | Recommended |
| Categories / tracks | TBD by submission form | Pick "Care coordination" or closest |

---

## 9. Repo visibility decision (you must pick one)

The repo is currently `PRIVATE` on GitHub. Two options:

| Option | Pros | Cons |
|---|---|---|
| **Make public** | Simplest for judges, looks professional | Source code visible to everyone forever |
| **Stay private + judge collaborator** | Source stays private | Devpost may not have a way to invite judges; Discord question worth asking |

**Recommendation: make public** unless you have a specific reason to keep it private. Hackathon judges expect to be able to inspect code. Run this to flip:

```bash
gh repo edit ankitlade12/loopguard --visibility public --accept-visibility-change-consequences
```

Before flipping, **scan git history one more time** for accidentally-committed secrets:

```bash
# If anything matches, STOP and rewrite history before going public
git log --all -p | grep -iE "sk-ant-|loopguard_api_key.*[a-zA-Z0-9+/=]{20,}|aws_secret" | head -20
```

`.env` is in `.gitignore` so it should be clean — but verify.

---

## 10. Cover image (optional but high-leverage)

Devpost shows the cover image as the thumbnail in the submission gallery. A clean cover image is the difference between judges clicking through and skimming past.

Brief in `docs/devpost-submission.md` §"Cover image / thumbnail brief":
- Split-card visual: red ("Open Risk") on left, green ("Loop Closed") on right
- Same patient avatar in both halves
- Title overlay: **LoopGuard**
- Tagline below

Tools: Figma free tier, Canva, or even Keynote → export PNG. 5 minutes if you have a basic template.

Skip if time-pressed; the demo video carries the submission.

---

## 11. The subscription / "Publish to Marketplace" question

The MCP Servers and A2A Agents pages show "You need to enable publishing on your subscription in order to publish your..."

**Status as of submission readiness:**
- ✅ Both MCP server AND A2A agent stub are configured + visible in Marketplace Studio
- ✅ MCP server status: "Published" — 7 tools (5 originals + 2 added in the final slice: `list_open_loops_for_patient`, `get_contract_history`)
- ✅ Discoverable + invokable from inside Prompt Opinion (verified live: all 7 tools called end-to-end in the LoopGuard Demo Agent, including the two new ones and red→green flows on the lung-nodule, hyperkalemia, and postpartum-HTN scenarios)
- ⚠️ Public-marketplace publish button greyed out (subscription gated)
- ❓ Discord question pending: does the literal rule "discovered and invoked within the platform" require public listing, or is in-platform discoverability sufficient?

**Submission strategy:**
1. Document the situation explicitly in Devpost write-up (paragraph in `devpost-submission.md`)
2. Show the "Published" status + 7-tool invocation in the demo video
3. Submit. If a judge needs more, they'll reach out; we have a clear story

**If Discord answers before submission:**
| Answer | Action |
|---|---|
| "In-platform invocation is sufficient" | Done — submit as is |
| "Public listing required, free hackathon path available" | Apply, wait for activation, re-test, then submit |
| "Public listing required, pay only" | Decide: $X for $25K prize pool. Pay if affordable. Otherwise submit anyway with documentation. |

---

## 12. Post-submission verification

Once you click Submit on Devpost:

1. **Open the published submission page** in an incognito window — confirm everything renders for a fresh viewer
2. **Click the demo video link** — confirm it plays
3. **Click the GitHub link** — confirm it loads (especially if you flipped visibility)
4. **Don't make changes** — Rule #16: "Once the Submission Period has ended, you may not make any changes or alterations." Even before the deadline, every edit costs reviewer-judgment confidence

---

## 13. The single-page checklist (print this before recording)

```
□ /health → 200, env=prod, mcp_auth=configured
□ /mcp initialize → SHARP under capabilities.extensions, 8 scopes, Patient.rs required
□ Bad key → 401
□ Server warmed (curl /health twice, second under 500ms)
□ Render dyno restarted within last hour (in-memory contract store empty for clean queue demo)
□ Browser: full screen, DND on, no notifications, clean profile
□ Prompt Opinion: General Chat OFF, LoopGuard Demo Agent active, Show Tool calls ON
□ Recording started, Ankit on prompts, Sai on narration (or solo single-voice)
□ Cue 1 — create lung-nodule contract → contract_id received
□ Cue 2 — check at day 21 against open bundle → loop_status: open_risk 🔴
□ Cue 3 — list open loops for patient-123 → returns the lung-nodule contract
□ Cue 4 — escalate to care coordinator → escalation_status: sent
□ Cue 5 — re-check against closed bundle → loop_status: closed 🟢
□ Cue 6 — get contract history → ordered events visible
□ Cue 7 — audit receipt → status: closed, escalated: true
□ Recording stopped, file <3 min, exported MP4
□ Uploaded to YouTube (unlisted)
□ URL copied
□ Devpost form fields pasted from docs/devpost-submission.md
□ Repo visibility decision actioned
□ Submit clicked
□ Incognito-window verification
```

---

## 14. Backup plan if Prompt Opinion misbehaves during recording

If the Prompt Opinion UI hangs / errors during the recording window:

1. Stop recording, take a deep breath
2. Run `curl https://loopguard.onrender.com/health` to confirm OUR server is up
3. Refresh Prompt Opinion, start a new chat session
4. Re-record from the last clean cue

If Prompt Opinion completely fails for hours:
- **Fallback: record the equivalent flow via the local Streamlit dashboard** (Phase 7 work — currently a placeholder, but could be wired in 30 min)
- AND show the live MCP server responding to a `curl` against `/mcp`
- Document the platform issue in the Devpost write-up explicitly
- Submit anyway

This satisfies the rule's spirit (project functions) even if the literal "within Prompt Opinion" presentation is briefly impaired by a platform outage outside your control.
