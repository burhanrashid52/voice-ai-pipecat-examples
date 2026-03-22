# Refactoring Plan

## Overview

Four areas of change:
1. Extract shared Firebase observer into a reusable module
2. Extract third-party HTTP clients into an `api/` folder
3. Rename API routes from example numbers to feature names, with modular routers
4. Add route-based navigation to the web app

---

## 1. Backend: Extract Firebase Observer

**Problem:** `FirebaseTranscriptObserver` and Firebase init code are duplicated in `03_observers_ui/bot.py` and `06_recall_meeting/bot.py`.

**Solution:** Extract into a shared `observers/` module.

### New files

```
backend/
└── observers/
    ├── __init__.py
    └── firebase_observer.py
```

`firebase_observer.py` contains:
- `FirebaseTranscriptObserver` class (extends `BaseObserver`, writes transcript to Firebase Realtime DB)
- `init_firebase(session_id)` helper (handles `firebase_admin.initialize_app` + returns `session_ref`)

### Modified files

- `backend/examples/03_observers_ui/bot.py` — remove duplicated observer class, import from `observers.firebase_observer`
- `backend/examples/06_recall_meeting/bot.py` — same

---

## 2. Backend: API Clients Folder

**Problem:** HTTP calls to Daily.co, Tavus, and Recall.ai are inlined in `app.py`, making it hard to reuse or test them independently.

**Solution:** Extract into typed async functions in a shared `api/` folder.

### New files

```
backend/
└── api/
    ├── __init__.py
    ├── daily.py    # create_room(), delete_room(), create_token(), get_room_info()
    ├── tavus.py    # create_conversation(), end_conversation()
    └── recall.py   # send_bot_to_meeting(), get_bot_status(), remove_bot()
```

### Modified files

- `backend/app.py` — remove inlined HTTP calls, import from `api/`
- Individual routers (see section 3) — use `api/` functions

---

## 3. Backend: Rename Routes + Modular Routers

**Problem:** Routes named `/api/01/...` through `/api/08/...` are opaque. All routes live in a single `app.py`, which will grow unwieldy.

**Solution:** Rename routes to reflect the feature they serve, and split into per-feature router files.

### Route renames

| Current | New | Feature |
|---------|-----|---------|
| `POST /api/01/start` | `POST /api/daily-bot/start` | Basic Daily bot |
| `POST /api/01/stop` | `POST /api/daily-bot/stop` | |
| `POST /api/02/start` | `POST /api/calendar-bot/start` | Calendar tool chain |
| `POST /api/02/stop` | `POST /api/calendar-bot/stop` | |
| `POST /api/03/start` | `POST /api/transcript-bot/start` | Observer + Firebase transcript |
| `POST /api/03/stop` | `POST /api/transcript-bot/stop` | |
| `POST /api/04/start` | `POST /api/model-switching/start` | Model switching |
| `POST /api/04/stop` | `POST /api/model-switching/stop` | |
| `GET  /api/05/info` | `GET  /api/websocket-bot/info` | WebSocket transport |
| `POST /api/05/reset` | `POST /api/websocket-bot/reset` | |
| `POST /api/06/start` | `POST /api/meeting-bot/start` | Recall.ai meeting bot |
| `GET  /api/06/status/{id}` | `GET  /api/meeting-bot/status/{id}` | |
| `POST /api/06/stop` | `POST /api/meeting-bot/stop` | |
| `GET  /api/06/ws/{id}` | `GET  /api/meeting-bot/ws/{id}` | |
| `POST /api/07/start` | `POST /api/avatar-iframe/start` | Tavus avatar (iframe) |
| `POST /api/07/stop` | `POST /api/avatar-iframe/stop` | |
| `POST /api/08/start` | `POST /api/avatar-webrtc/start` | Tavus avatar (WebRTC) |
| `POST /api/08/stop` | `POST /api/avatar-webrtc/stop` | |

### New router files

Each router lives inside its example folder:

```
backend/examples/
├── 01_basic_daily/router.py        # /api/daily-bot/*
├── 02_tool_chain/router.py         # /api/calendar-bot/*
├── 03_observers_ui/router.py       # /api/transcript-bot/*
├── 04_model_switching/router.py    # /api/model-switching/*
├── 05_websocket_flutter/router.py  # /api/websocket-bot/*
├── 06_recall_meeting/router.py     # /api/meeting-bot/*
├── 07_avatar_tavus/router.py       # /api/avatar-iframe/*
└── 08_avatar_tavus_webrtc/router.py # /api/avatar-webrtc/*
```

Routers are loaded via `importlib` in `app.py` (example folder names start with digits, so standard dot-import is not possible).

### Modified files

- `backend/app.py` — becomes lean: startup/shutdown hooks, shared `aiohttp` session, `_load_router()` helper, and `app.include_router(...)` calls only

---

## 4. Frontend: Route-Based Navigation

**Problem:** Navigation is state-based (`activeExample` string in `App.tsx`). The URL never changes, so users can't deep-link to an example or use browser back/forward.

**Solution:** Add React Router with one URL path per example. Sidebar stays permanently visible; only the right panel swaps.

### Dependency

```
npm install react-router-dom
```

### URL routes

| Path | Example |
|------|---------|
| `/` | redirect → `/daily-bot` |
| `/daily-bot` | Example 01 — Basic Daily Bot |
| `/calendar-bot` | Example 02 — Calendar Tool Chain |
| `/transcript-bot` | Example 03 — Observers + Transcript |
| `/model-switching` | Example 04 — Model Switching |
| `/websocket-bot` | Example 05 — WebSocket Transport |
| `/meeting-bot` | Example 06 — Recall.ai Meeting Bot |
| `/avatar-iframe` | Example 07 — Tavus Avatar (iframe) |
| `/avatar-webrtc` | Example 08 — Tavus Avatar (WebRTC) |

### Modified files

- `web-app/src/App.tsx`
  - Wrap in `<BrowserRouter>`
  - Replace `activeExample` state + conditional rendering with `<Routes>` / `<Route>`
  - Sidebar uses `<NavLink to="/daily-bot">` etc. (active class applied automatically)
- `web-app/src/api/backendClient.ts`
  - Update all endpoint URLs from `/api/01/...` → `/api/daily-bot/...` etc.

---

## Full File Change Summary

### New files

| File | Purpose |
|------|---------|
| `backend/observers/__init__.py` | Package marker |
| `backend/observers/firebase_observer.py` | Shared Firebase observer + init helper |
| `backend/api/__init__.py` | Package marker |
| `backend/api/daily.py` | Daily.co HTTP client functions |
| `backend/api/tavus.py` | Tavus HTTP client functions |
| `backend/api/recall.py` | Recall.ai HTTP client functions |
| `backend/examples/01_basic_daily/router.py` | Route handlers for `/api/daily-bot/*` |
| `backend/examples/02_tool_chain/router.py` | Route handlers for `/api/calendar-bot/*` |
| `backend/examples/03_observers_ui/router.py` | Route handlers for `/api/transcript-bot/*` |
| `backend/examples/04_model_switching/router.py` | Route handlers for `/api/model-switching/*` |
| `backend/examples/05_websocket_flutter/router.py` | Route handlers for `/api/websocket-bot/*` |
| `backend/examples/06_recall_meeting/router.py` | Route handlers for `/api/meeting-bot/*` |
| `backend/examples/07_avatar_tavus/router.py` | Route handlers for `/api/avatar-iframe/*` |
| `backend/examples/08_avatar_tavus_webrtc/router.py` | Route handlers for `/api/avatar-webrtc/*` |

### Modified files

| File | Change |
|------|--------|
| `backend/app.py` | Remove route handlers + inlined HTTP calls; add `include_router()` calls |
| `backend/examples/03_observers_ui/bot.py` | Import observer from `observers/` |
| `backend/examples/06_recall_meeting/bot.py` | Import observer from `observers/` |
| `web-app/src/App.tsx` | Add React Router; replace state navigation with `<NavLink>` + `<Route>` |
| `web-app/src/api/backendClient.ts` | Rename all API endpoint URLs |

### Docs to update (per CLAUDE.md)

- `pipecat-demo-plan.md`
- `video-script.md`
