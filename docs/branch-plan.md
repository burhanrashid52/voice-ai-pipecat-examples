# Branch Plan: Per-Example Flattened Branches

## Goal

Create isolated Git branches for each example where only the relevant code exists, with a flattened structure (no nested `backend/examples/` hierarchy). Anyone checking out a specific branch sees only the code relevant to that example.

---

## Target Structure: `example-01-daily` Branch

```
pipecate-demo-examples/
├── backend/
│   ├── main.py             # FastAPI app + route + bot pipeline, all in one file
│   ├── requirements.txt    # Trimmed to only example-01 deps
│   └── api/
│       └── daily.py        # Daily.co API helper (pure HTTP client, kept separate for clarity)
├── web-app/
│   ├── src/
│   │   ├── main.tsx            # Entry point
│   │   ├── App.tsx             # Renders the single example directly, no React Router
│   │   └── api/
│   │       └── backendClient.ts
│   └── ...
├── .env.example
└── README.md               # Example-specific setup and run instructions
```

**No `mobile-app/`** — example-01 uses only the web app.  
**No `examples/` subfolder** — everything lives at `backend/` root.  
**No `app.py` + `router.py` split** — that separation only makes sense when hosting all examples together; for a single demo it's just noise.  
**No React Router** — one example, one page, render it directly in `App.tsx`.

---

## Branch Naming Convention

`example-{number}-{service-slug}` — number keeps ordering, slug describes the key service(s) used.

| Branch name | Description |
|---|---|
| `example-01-daily` | Basic Daily.co voice bot |
| `example-02-google-calendar` | Daily.co + Google Calendar tools |
| `example-03-firebase` | Daily.co + Firebase transcript observers |
| `example-04-websocket-flutter` | WebSocket transport + Flutter mobile app |
| `example-05-twilio` | Twilio PSTN phone call |
| `example-06-recall` | Recall.ai meeting bot |
| `example-07-tavus-iframe` | Tavus avatar via iframe |
| `example-08-tavus-webrtc` | Tavus avatar via custom WebRTC |

---

## Migration Steps (Per Branch)

1. Create branch from `master`
2. Delete all unneeded folders/files (including `mobile-app/` for non-Flutter examples)
3. Merge `app.py`, `router.py`, and `bot.py` into a single `backend/main.py`
4. Keep only the relevant API helper (e.g. `daily.py`) in `backend/api/`
5. Trim `requirements.txt` to only needed packages
6. Remove React Router from `web-app/`; render the single example directly in `App.tsx`
7. Strip all unrelated example components from `web-app/src/`
8. Update `README.md` with example-specific setup, run instructions, **and a full walkthrough** covering: data flow, pipeline explanation, key code sections with snippets, and a diff table vs the previous example
9. Remove leftover empty directories from disk (e.g. `backend/examples/`, `backend/observers/`, `backend/tools/`, `mobile-app/` build artifacts) — these are not tracked by git but persist after `git rm`

---

## Status

| Branch | Status |
|---|---|
| `example-01-daily` | Done |
| `example-02-google-calendar` | Done |
| `example-03-firebase` | Not started |
| `example-04-websocket-flutter` | Not started |
| `example-05-twilio` | Not started |
| `example-06-recall` | Not started |
| `example-07-tavus-iframe` | Not started |
| `example-08-tavus-webrtc` | Not started |

---

## Per-Example: What Gets Kept

| Branch | Backend | Web app | Mobile app | Extra services |
|---|---|---|---|---|
| `example-01-daily` | main.py, api/daily.py | Single component, no router | No | None |
| `example-02-google-calendar` | main.py, api/daily.py, api/google_calendar.py | Single component, no router | No | Google Calendar |
| `example-03-firebase` | main.py, api/daily.py, api/firebase.py | Single component, no router | No | Firebase |
| `example-04-websocket-flutter` | main.py | Single component, no router | Yes | None |
| `example-05-twilio` | main.py, api/twilio.py | Single component, no router | No | Twilio |
| `example-06-recall` | main.py, api/recall.py | Single component, no router | No | Recall.ai |
| `example-07-tavus-iframe` | main.py, api/tavus.py | Single component, no router | No | Tavus |
| `example-08-tavus-webrtc` | main.py, api/tavus.py | Single component, no router | No | Tavus |

---

## Decisions

- **Backend** — merge `app.py`, `router.py`, and `bot.py` into a single `main.py`. The multi-file split is only warranted when all examples run together; for a standalone demo it adds noise.
- **Web app** — flatten fully. No React Router, no `examples/` subfolder. `App.tsx` renders the one example component directly.
- **README** — write an example-specific README per branch covering env vars, dependencies, how to run, and a full walkthrough following this structure:

### README Walkthrough Structure (standard for all branches)

Every section in the walkthrough follows the same pattern: **ASCII diagram first, code snippet second, prose explanation third.**

Required sections, in order:

1. **The big picture** — end-to-end box diagram: browser → FastAPI → bot pipeline → browser. Show every hop with labelled arrows.
2. **Session lifecycle** — sequence diagram: browser ↔ FastAPI ↔ external service (Daily, Twilio, etc.). Show the handshake, what tokens/URLs are returned, and when the bot joins.
3. **The Pipecat pipeline** — frame-by-frame flow diagram showing each stage, the frame type travelling between stages, and any branching (e.g. tool calls). Then the `Pipeline([...])` + `PipelineTask` + `PipelineRunner` code.
4. **Key components** — one subsection per service (Transport, STT, LLM, TTS, and any extras). Each subsection: mini I/O flow diagram → constructor/config code → explanation of the key parameters.
5. **Event handlers** — table mapping event name → action taken. Then handler code. Explain *why* each handler exists (not just what it does).
6. **FastAPI server** — startup/lifespan flow, then route flow, then full code for lifespan + routes. Explain async task pattern and shared state.
7. **External service helper** (if any, e.g. `daily.py`, `google_calendar.py`) — function flow diagram → code → explanation of auth model and token/credential strategy.
8. **React frontend** — state machine diagram (idle → loading → active → error) → API call signatures → iframe/UI code. Explain the `?t=token` pattern or equivalent.
9. **What's different from the previous example** — comparison table: pipeline, context, new functions/services, new env vars. One sentence summarising the additive change.
10. **Key files** — table: file path → one-line purpose.
