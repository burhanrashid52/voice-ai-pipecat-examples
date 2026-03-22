# Branch Strategy Plan: Per-Example Demo Branches

## Goal

- **`master`** — everything, structured (current state, unchanged)
- **`example-1-basic-daily`** through **`example-8-avatar-tavus-webrtc`** — one branch per example, flattened so you can just `git checkout example-1-basic-daily` and run it

---

## What "Flattened" Means

Each example branch will have only the files needed for that example, with a simplified flat structure:

```
backend/
  app.py          ← stripped to only load that example's router/bot
  bot.py          ← moved from examples/0X_.../bot.py
  router.py       ← moved from examples/0X_.../router.py
  requirements.txt
  api/            ← only the helpers that example needs
  tools/          ← only if needed by that example
  observers/      ← only if needed by that example
web-app/          ← only the one component for that example active
.env.example      ← only the keys that example needs
WALKTHROUGH.md    ← updated to reflect flat paths (no examples/ subfolder)
```

Each branch is created from `master` (not chained from the previous example), so they are fully independent.

---

## Branches Overview

| Branch | Example | Key additions vs previous |
|--------|---------|--------------------------|
| `example-1-basic-daily` | Basic Daily.co voice bot | Daily transport, STT, LLM, TTS, VAD |
| `example-2-tool-chain` | Google Calendar tool chain | Function calling, tool execution |
| `example-3-observers-ui` | Transcript UI with observers | Firebase observer, transcript display |
| `example-4-model-switching` | Live model switching | Hot-swap LLM during conversation |
| `example-5-websocket-flutter` | WebSocket + Flutter mobile | WebSocket transport, mobile client |
| `example-6-recall-meeting` | Recall.ai meeting bot | Recall API, meeting join |
| `example-7-avatar-tavus` | Tavus avatar (iframe) | Tavus CVI, iframe embed |
| `example-8-avatar-tavus-webrtc` | Tavus avatar (WebRTC) | Custom WebRTC integration |

---

## Execution Plan

Work through one example at a time. Test before moving to the next.

---

### Step 1 — `example-1-basic-daily`

**Branch from:** `master`

**Backend changes:**
- Move `backend/examples/01_basic_daily/bot.py` → `backend/bot.py`
- Move `backend/examples/01_basic_daily/router.py` → `backend/router.py`
- Simplify `backend/app.py` — remove all other example routers, recall sessions, WebSocket bot logic; only load this example's router
- Remove `backend/examples/` directory entirely
- Remove `backend/tools/`, `backend/observers/`
- Keep only `backend/api/daily.py` (remove `tavus.py`, `recall.py`)

**Frontend changes:**
- Remove all components except `DailyRoom.tsx`
- Simplify `web-app/src/App.tsx` to only render `DailyRoom`
- Remove unused API calls from `backendClient.ts`

**Env:**
- Trim `.env.example` to: `DAILY_API_KEY`, `OPENAI_API_KEY`, `CARTESIA_API_KEY`

**Docs:**
- Update `WALKTHROUGH.md` — change all file references from `backend/examples/01_basic_daily/bot.py` → `backend/bot.py`, etc.

**Test:** Run backend + web app, verify basic voice bot works end-to-end.

---

### Step 2 — `example-2-tool-chain`

**Branch from:** `master`

**Backend changes:**
- Move `backend/examples/02_tool_chain/bot.py` → `backend/bot.py`
- Move `backend/examples/02_tool_chain/router.py` → `backend/router.py`
- Simplify `backend/app.py` — only load example 02's router
- Remove `backend/examples/` directory entirely
- Keep `backend/tools/google_calendar.py`
- Keep `backend/api/daily.py`
- Remove `backend/observers/`

**Frontend changes:**
- Remove all components except `CalendarBot.tsx`
- Simplify app to only render `CalendarBot`

**Env:**
- Trim `.env.example` to: `DAILY_API_KEY`, `OPENAI_API_KEY`, `CARTESIA_API_KEY`, `GOOGLE_CALENDAR_*`

**Docs:**
- Update `WALKTHROUGH.md` path references

**Test:** Verify tool chain / calendar integration works.

---

### Step 3 — `example-3-observers-ui`

**Branch from:** `master`

**Backend changes:**
- Move `backend/examples/03_observers_ui/bot.py` → `backend/bot.py`
- Move `backend/examples/03_observers_ui/router.py` → `backend/router.py`
- Simplify `backend/app.py` — only load example 03's router
- Remove `backend/examples/` directory entirely
- Keep `backend/observers/firebase_observer.py`
- Keep `backend/api/daily.py`
- Remove `backend/tools/`

**Frontend changes:**
- Remove all components except `ObserversUI.tsx`
- Simplify app to only render `ObserversUI`

**Env:**
- Trim `.env.example` to: `DAILY_API_KEY`, `OPENAI_API_KEY`, `CARTESIA_API_KEY`, `FIREBASE_*`

**Docs:**
- Update `WALKTHROUGH.md` path references

**Test:** Verify transcript observer and Firebase UI update in real time.

---

### Step 4 — `example-4-model-switching`

**Branch from:** `master`

**Backend changes:**
- Move `backend/examples/04_model_switching/bot.py` → `backend/bot.py`
- Move `backend/examples/04_model_switching/router.py` → `backend/router.py`
- Simplify `backend/app.py` — only load example 04's router
- Remove `backend/examples/` directory entirely
- Remove `backend/tools/`, `backend/observers/`
- Keep `backend/api/daily.py`

**Frontend changes:**
- Remove all components except `ModelSwitching.tsx`
- Simplify app to only render `ModelSwitching`

**Env:**
- Trim `.env.example` to: `DAILY_API_KEY`, `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `CARTESIA_API_KEY`

**Docs:**
- Update `WALKTHROUGH.md` path references

**Test:** Verify model hot-swap works mid-conversation.

---

### Step 5 — `example-5-websocket-flutter`

**Branch from:** `master`

**Backend changes:**
- Move `backend/examples/05_websocket_flutter/bot.py` → `backend/bot.py`
- Move `backend/examples/05_websocket_flutter/router.py` → `backend/router.py`
- Simplify `backend/app.py` — only load example 05's router + WebSocket bot startup
- Remove `backend/examples/` directory entirely
- Remove `backend/tools/`, `backend/observers/`, `backend/api/daily.py`, `backend/api/tavus.py`, `backend/api/recall.py`

**Frontend changes:**
- Remove all components except `WebSocketFlutter.tsx`
- Simplify app to only render `WebSocketFlutter`

**Mobile:**
- Keep `mobile-app/` as-is (it's the demo client for this example)

**Env:**
- Trim `.env.example` to: `OPENAI_API_KEY`, `CARTESIA_API_KEY`, `WS_BOT_PORT`

**Docs:**
- Update `WALKTHROUGH.md` path references

**Test:** Verify Flutter app connects via WebSocket and voice works.

---

### Step 6 — `example-6-recall-meeting`

**Branch from:** `master`

**Backend changes:**
- Move `backend/examples/06_recall_meeting/bot.py` → `backend/bot.py`
- Move `backend/examples/06_recall_meeting/router.py` → `backend/router.py`
- Simplify `backend/app.py` — only load example 06's router; keep `_recall_sessions` state, remove all others
- Remove `backend/examples/` directory entirely
- Keep `backend/api/daily.py`, `backend/api/recall.py`
- Remove `backend/tools/`, `backend/observers/`

**Frontend changes:**
- Remove all components except `RecallMeeting.tsx`
- Simplify app to only render `RecallMeeting`

**Env:**
- Trim `.env.example` to: `DAILY_API_KEY`, `OPENAI_API_KEY`, `CARTESIA_API_KEY`, `RECALL_API_KEY`

**Docs:**
- Update `WALKTHROUGH.md` path references

**Test:** Verify Recall bot joins a meeting and transcribes/responds.

---

### Step 7 — `example-7-avatar-tavus`

**Branch from:** `master`

**Backend changes:**
- Move `backend/examples/07_avatar_tavus/bot.py` → `backend/bot.py`
- Move `backend/examples/07_avatar_tavus/router.py` → `backend/router.py`
- Simplify `backend/app.py` — only load example 07's router
- Remove `backend/examples/` directory entirely
- Keep `backend/api/daily.py`, `backend/api/tavus.py`
- Remove `backend/tools/`, `backend/observers/`, `backend/api/recall.py`

**Frontend changes:**
- Remove all components except `TavusAvatar.tsx`
- Simplify app to only render `TavusAvatar`

**Env:**
- Trim `.env.example` to: `DAILY_API_KEY`, `OPENAI_API_KEY`, `CARTESIA_API_KEY`, `TAVUS_API_KEY`, `TAVUS_REPLICA_ID`

**Docs:**
- Update `WALKTHROUGH.md` path references

**Test:** Verify Tavus avatar loads in iframe and responds.

---

### Step 8 — `example-8-avatar-tavus-webrtc`

**Branch from:** `master`

**Backend changes:**
- Move `backend/examples/08_avatar_tavus_webrtc/bot.py` → `backend/bot.py`
- Move `backend/examples/08_avatar_tavus_webrtc/router.py` → `backend/router.py`
- Simplify `backend/app.py` — only load example 08's router
- Remove `backend/examples/` directory entirely
- Keep `backend/api/daily.py`, `backend/api/tavus.py`
- Remove `backend/tools/`, `backend/observers/`, `backend/api/recall.py`

**Frontend changes:**
- Remove all components except `TavusAvatarWebRTC.tsx`
- Simplify app to only render `TavusAvatarWebRTC`

**Env:**
- Trim `.env.example` to: `DAILY_API_KEY`, `OPENAI_API_KEY`, `CARTESIA_API_KEY`, `TAVUS_API_KEY`, `TAVUS_REPLICA_ID`

**Docs:**
- Update `WALKTHROUGH.md` path references

**Test:** Verify custom WebRTC avatar integration works end-to-end.

---

## Rules

1. **Always branch from `master`**, never from a previous example branch.
2. **Never touch `master`** — it stays as the full structured showcase.
3. **One example at a time** — complete and test before moving to the next.
4. **WALKTHROUGH.md must be updated** on every example branch to reflect flat paths.
5. **`pipecat-demo-plan.md` and `video-script.md`** stay on `master` only; example branches don't need them.

---

## Keeping Example Branches in Sync with Master

Whenever a change is made to `master` (bug fix, refactor, dependency update, shared utility change, etc.), the affected example branch(es) must be updated to reflect that change.

### What triggers a sync

| Change on `master` | Branches to update |
|--------------------|--------------------|
| `backend/api/daily.py` changed | All branches that include it (1–4, 6–8) |
| `backend/api/tavus.py` changed | `example-7-avatar-tavus`, `example-8-avatar-tavus-webrtc` |
| `backend/api/recall.py` changed | `example-6-recall-meeting` |
| `backend/tools/google_calendar.py` changed | `example-2-tool-chain` |
| `backend/observers/firebase_observer.py` changed | `example-3-observers-ui` |
| `backend/requirements.txt` changed | All branches |
| `.env.example` changed | All branches (apply only the keys relevant to that branch) |
| A specific example's `bot.py` or `router.py` changed | That example's branch only |
| Web component changed (e.g. `DailyRoom.tsx`) | The branch that uses that component |

### How to sync

1. Identify which files changed on `master` and which branches are affected (use the table above).
2. For each affected branch:
   - Check out the branch
   - Cherry-pick the relevant commit(s) from `master`, **or** manually apply the change to the flat file paths in that branch
   - Update `WALKTHROUGH.md` if any referenced line numbers or file paths changed
   - Test the example still works
3. Commit the sync with a message like: `sync: apply <description of change> from master`

### When this plan file itself changes

If `branch-plan.md` on `master` is updated (e.g. a new rule is added, a step is revised), review all in-progress or future example branches and apply the updated guidance before proceeding.
