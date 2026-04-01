# Pipecat Feature Showcase — Video Script

Detailed step-by-step script for recording the demo video. Each section includes what to say, what to show on screen, and what to demo live.

**Total estimated runtime:** ~27 minutes

---

## 1. Intro (1 min)

**On screen:** Title card / repo landing page

**Talk track:**
- "Hey everyone, today I'm going to walk you through Pipecat — an open-source Python framework for building real-time voice and multimodal conversational AI agents."
- "We're going to start with the simplest possible example and progressively add features — tool calling, real-time UI updates, phone calls over PSTN, mobile apps, meeting bots, and even human avatars."
- "By the end, you'll see how flexible Pipecat is and how quickly you can build production-grade voice AI."
- "Everything I show today is in this repo — link in the description."

**Show:** Brief scroll through the repo structure, point out the examples folder.

---

## 2. How Pipecat Works — Architecture Diagram (2 min)

**On screen:** Architecture diagram (prepared slide or animated graphic)

**Talk track:**
- "Before we jump into code, let me show you how Pipecat works under the hood."
- "At its core, Pipecat is a pipeline — data flows through a series of processors, left to right."
- "On the left, you have **transport** — that's how audio and video gets in and out. This could be Daily.co for WebRTC, a raw WebSocket, or even a third-party service like Recall.ai for meeting bots."
- "Next, the audio hits a **Speech-to-Text** service — like OpenAI Whisper or Deepgram — which transcribes it into text."
- "That text goes to an **LLM** — OpenAI, Gemini, Claude, you name it. Pipecat supports swapping these out easily. The LLM can also call **tools** — functions you define, like checking a calendar or searching flights."
- "The LLM's response then goes to a **Text-to-Speech** service — Cartesia, ElevenLabs — which converts it back to audio."
- "Optionally, that audio can also go to a **video avatar** service like Tavus or HeyGen, which generates a synchronized talking head."
- "Finally, the audio (and video) goes back out through the transport to the user."
- "The key thing is: every piece is modular and swappable. You can mix and match transports, LLMs, TTS engines, and avatar providers without changing the rest of your pipeline."
- "On top of all this, Pipecat has **observers** — hooks that let you tap into any frame flowing through the pipeline. We'll use those to push real-time updates to a UI."

**Show (diagram elements):**
```
[Transport In] → [STT] → [LLM + Tools] → [TTS] → [Avatar (optional)] → [Transport Out]
     ↑                        ↑                                              ↓
  Daily.co              Google Calendar                                   Daily.co
  WebSocket             Flight Search                                     WebSocket
  Recall.ai             Hotel Search                                      Recall.ai
                              ↓
                        [Observers] → Firebase → Web App / Mobile App
```

- Highlight each block as you talk about it
- Show the swappable services underneath each block (multiple LLM logos, multiple TTS logos, etc.)

---

## 3. Example 01: Basic Daily.co Bot (3 min)

**On screen:** Code editor + Daily.co room in browser

### Step 3a: Setup & API Keys
**Talk track:**
- "Let's start with the absolute basics. To run this first example, we need three API keys."
- Walk through each key:
  - **Daily.co** — "Go to dashboard.daily.co, sign up, grab your API key from Developers → API Keys. Daily gives us WebRTC transport — that's how audio goes in and out."
  - **OpenAI** — "Go to platform.openai.com, create an API key. This powers our LLM and speech-to-text."
  - **Cartesia** (or ElevenLabs) — "Go to play.cartesia.ai, get an API key. This is our text-to-speech engine."
- "Add all three to your `.env` file."

**Show:** `.env.example` file, briefly show each dashboard.

### Step 3b: Code Walkthrough
**Talk track:**
- "Here's the entire bot — it's about 30 lines of Python."
- Walk through the pipeline: `transport.input() → stt → llm → tts → transport.output()`
- "That's it. Audio comes in from Daily, gets transcribed, sent to the LLM, converted to speech, and sent back."
- "If you want a deeper understanding of how every piece connects — the VAD, the context aggregator, how the FastAPI server spawns the bot, and the full data flow — I've written a detailed walkthrough in the repo: `backend/examples/01_basic_daily/WALKTHROUGH.md`. Open that alongside the code and it'll all click."

**Show:** Highlight the pipeline code in the editor. Briefly flip to `WALKTHROUGH.md` in the editor to show the data flow diagram, then come back to the live demo.

### Step 3c: Live Demo
**Talk track:**
- "Let's run it and talk to our bot."
- Start the server, open the Daily room in browser
- Have a short conversation with the bot
- "And just like that, we have a working voice AI agent."

**Show:** Terminal running the server, browser with Daily room, live conversation.

---

## 4. Example 02: Tool Chain — Google Calendar (3 min)

**On screen:** Code editor + Daily.co room + calendar

### Step 3a: New API Key
**Talk track:**
- "Now let's make this bot actually useful. We're going to give it access to our Google Calendar."
- "We need one new key — Google Calendar credentials."
  - **Google Calendar** — "Go to console.cloud.google.com, enable the Google Calendar API, create OAuth credentials or a service account key."
- "The Daily, OpenAI, and Cartesia keys from before — those carry over, no changes needed."

**Show:** Google Cloud Console → enabling Calendar API → creating credentials.

### Step 4b: Code Walkthrough
**Talk track:**
- "We take our Example 01 bot and add two tool functions — `get_upcoming_events` and `create_event`."
- "Each function is a plain async Python function. The LLM decides when to call them — we just define what they do."
- Walk through `get_upcoming_events`: "We call the Google Calendar API, grab the next N events, and return them as a list of dicts. Pipecat serialises the result back into the LLM context automatically."
- Walk through `create_event`: "We parse the ISO 8601 start time the LLM gives us, compute the end time, and call `events().insert()`."
- "To wire them in, we call `llm.register_function()` for each tool, and pass the OpenAI-format tool definitions to `OpenAILLMContext`."
- "The pipeline is identical to Example 01 — we didn't touch transport, STT, or TTS. That's the point."

**Key code lines:**
- [`backend/examples/02_tool_chain/bot.py:109`](backend/examples/02_tool_chain/bot.py) — `llm.register_function("get_upcoming_events", get_upcoming_events)`
- [`backend/examples/02_tool_chain/bot.py:110`](backend/examples/02_tool_chain/bot.py) — `llm.register_function("create_event", create_event)`
- [`backend/examples/02_tool_chain/bot.py:169`](backend/examples/02_tool_chain/bot.py) — `context = OpenAILLMContext(messages, tools)` — tools list passed here

**Show:** Highlight `register_function` calls and the `tools` list in the code.

### Step 4c: Live Demo
**Talk track:**
- "Let's ask the bot: 'What's on my calendar today?'"
- Bot fetches events and reads them back
- "Now let's say: 'Schedule a meeting with John at 3pm tomorrow'"
- Bot creates the event, confirms
- "We just went from a basic chatbot to a useful assistant in about 20 lines of new code."

**Show:** Live conversation, Google Calendar updating in real-time.

---

## 5. Example 03: Observers — Firebase Realtime (2 min)

**On screen:** Code editor + web app + mobile app side by side

### Step 5a: New API Keys
**Talk track:**
- "So far we can talk to the bot and it does things, but we can't see what's happening. Let's fix that with observers and Firebase."
- "We need Firebase credentials — three things:"
  - **Firebase Service Account** — "Firebase Console → Project Settings → Service Accounts → Generate new private key"
  - **Firebase Database URL** — "Create a Realtime Database in Firebase Console, copy the URL"
  - **Firebase web/mobile config** — "Add a web app and a Flutter app in Firebase Console, copy the config"
- "All previous keys carry over."

**Show:** Firebase Console setup.

### Step 5b: Code Walkthrough
**Talk track:**
- "Pipecat has this concept of observers — you can hook into any frame flowing through the pipeline."
- "We write a class that extends `BaseObserver` and overrides `on_push_frame`. We check the frame type — if it's a `TranscriptionFrame` with `finalized=True`, that's the user's committed utterance. If it's an `LLMFullResponseEndFrame`, we've got the full bot reply."
- "Neither of these changes the pipeline at all. The observer is read-only — it just watches."
- "We write each message to Firebase Realtime Database under `sessions/{session_id}/messages/`. Firebase pushes the update to every connected client immediately."
- "On the frontend, a single `onValue` listener on that Firebase path re-renders the transcript panel every time a new message lands."

**Key code lines:**
- [`backend/examples/03_observers_ui/bot.py:44`](backend/examples/03_observers_ui/bot.py) — `FirebaseTranscriptObserver` class definition
- [`backend/examples/03_observers_ui/bot.py:57`](backend/examples/03_observers_ui/bot.py) — `TranscriptionFrame` capture (user utterance)
- [`backend/examples/03_observers_ui/bot.py:63`](backend/examples/03_observers_ui/bot.py) — `LLMTextFrame` accumulation (streaming tokens)
- [`backend/examples/03_observers_ui/bot.py:67`](backend/examples/03_observers_ui/bot.py) — `LLMFullResponseEndFrame` triggers the Firebase write
- [`backend/examples/03_observers_ui/bot.py:141`](backend/examples/03_observers_ui/bot.py) — `observers=[observer]` passed to `PipelineTask`
- [`web-app/src/components/ObserversUI.tsx:55`](web-app/src/components/ObserversUI.tsx) — `onValue` Firebase listener in React

**Show:** Observer class in editor, `PipelineTask(observers=[observer])`, Firebase write in `_write_message`, frontend `onValue` listener.

### Step 5c: Live Demo
**Talk track:**
- "Watch the web app and mobile app side by side as I talk to the bot."
- Have a conversation — show the transcript appearing in real-time on both screens
- "Both clients see the exact same updates, in real time. That's the power of observers + Firebase."

**Show:** Split screen — Daily room, web app transcript, mobile app transcript all updating live.

---

## 6. Example 04: Twilio Phone Call (2 min)

**On screen:** Code editor + web app transcript panel + phone

### Step 6a: New API Keys
**Talk track:**
- "What if you want your bot to answer a regular phone call? No app, no browser — just a phone number. That's Twilio."
- "Three new keys:"
  - **Twilio Account SID** — "Go to console.twilio.com, it's right on the dashboard"
  - **Twilio Auth Token** — "Same page, right next to Account SID"
  - **Twilio Phone Number** — "Buy a number in the Twilio console — it's a few cents a month"
- "Everything else carries over. No Daily key needed for this one."

**Show:** Twilio console dashboard, Phone Numbers page.

### Step 6b: Code Walkthrough
**Talk track:**
- "Twilio's Media Streams feature sends us the caller's audio as raw mulaw PCM over a WebSocket connection. We expose a WebSocket endpoint — Pipecat's `TwilioTransport` wraps that socket and handles the encoding/decoding."
- "The pipeline is identical to every other example: `transport.input() → STT → LLM → TTS → transport.output()`. We didn't touch the pipeline — just the transport."
- "We also expose an HTTP endpoint for Twilio's Voice webhook. When someone dials our number, Twilio hits that endpoint and we return TwiML — a small XML blob that tells Twilio to start a Media Stream to our WebSocket URL."
- "The Firebase transcript observer carries over unchanged — the web dashboard shows the live transcript of the phone call."

**Key code lines:**
- `backend/examples/04_twilio_phone/bot.py` — `TwilioTransport(websocket, ...)` and pipeline setup
- `backend/examples/04_twilio_phone/router.py` — `POST /api/phone-bot/incoming` (TwiML response) and `WS /api/phone-bot/ws` (Media Streams endpoint)

**Show:** TwiML response in router, `TwilioTransport` constructor, pipeline code (unchanged from earlier examples).

### Step 6c: Live Demo
**Talk track:**
- "I've got my Twilio number configured. Let me dial it live..."
- Call the number from a real phone — show the incoming call connecting
- "The bot picks up. Watch the transcript panel on the web app as we talk."
- Have a short conversation, calendar tool if relevant
- "A real phone call, processed by Pipecat, same pipeline as everything else. Transport-agnostic."

**Show:** Phone call audio, web app transcript updating in real time.

---

## 7. Example 05: WebSocket Transport — Flutter App (3 min)

**On screen:** Code editor + Flutter app on device/emulator

### Step 7a: API Keys
**Talk track:**
- "No new keys for this one — and that's the point. We're dropping Daily.co entirely and using raw WebSocket transport instead."
- "We still use OpenAI, Cartesia, and Firebase from before."

### Step 7b: Code Walkthrough
**Talk track:**
- "On the backend, we swap `DailyTransport` for `WebsocketServerTransport`. That's a one-line change in the pipeline."
- "We also add a `ProtobufFrameSerializer` — that's how Pipecat encodes audio frames as binary Protocol Buffer messages over the wire. The Flutter app uses the same protobuf schema."
- "The bot spawns its own WebSocket server on a dedicated port. The web UI shows you the `ws://` URL and session ID to paste into the Flutter app."
- "The Flutter app does two things over WebSocket:"
  - "Captures microphone audio and encodes it as `InputAudioRawFrame` protobuf messages, streamed to the server"
  - "Receives `OutputAudioRawFrame` protobuf messages back and plays the audio on the device speaker"
- "We have animations — a waveform pulse when you're speaking, and another when the bot is responding."
- "And the Firebase transcript works exactly the same — same `FirebaseTranscriptObserver`, same frontend listener."

**Show:** `bot.py` transport swap (highlight the single constructor change), `WebsocketServerParams` with `ProtobufFrameSerializer`, `app.py` `/api/websocket-bot/info` (port allocation, no Daily room), web UI showing `ws_url`, Flutter WebSocket + audio code, animation widgets.

### Step 7c: Live Demo
**Talk track:**
- "Here's the Flutter app running on my phone. Watch the outgoing waveform as I speak..."
- Speak into the phone — show outgoing animation
- "And now the incoming waveform as the bot responds..."
- Bot responds — show incoming animation
- "The transcript updates on the phone just like on the web. Full voice AI, no Daily, no WebRTC — just a WebSocket."

**Show:** Flutter app with waveform animations, live conversation, transcript updating.

---

## 8. Example 06: Recall.ai — Meeting Bot (3 min)

**On screen:** Code editor + Zoom/Google Meet + web app

### Step 8a: New API Key
**Talk track:**
- "What if you want your bot in an existing meeting — Zoom, Google Meet, or Teams? That's where Recall.ai comes in."
- "One new key:"
  - **Recall.ai** — "Go to app.recall.ai, sign up, grab your API key"
- "Everything else carries over."

**Show:** Recall.ai dashboard briefly.

### Step 8b: Code Walkthrough
**Talk track:**
- "The key concept here is Pipecat's serializer abstraction. Recall.ai delivers audio as JSON events — not raw PCM — so we write a custom `RecallFrameSerializer` to bridge the two."
- "Recall connects TO our WebSocket endpoint and pushes `audio_mixed_raw.data` events — JSON with a base64-encoded 16kHz mono PCM buffer inside."
- "`RecallFrameSerializer.deserialize()` unpacks that JSON into an `InputAudioRawFrame`. From that point the pipeline is identical to every other example: STT → LLM → TTS → Firebase transcript."
- "For output, `serialize()` encodes TTS audio frames back as JSON on the same WebSocket. If a client is listening, it can decode and play the audio. If nobody is listening, the frames are silently dropped — that's fine. We're showcasing the transcript on the web UI, not audio playback into the meeting."
- "When we create the Recall bot, we tell it where to push audio by passing `recording_config.realtime_endpoints` with our server's WebSocket URL. For local dev you need ngrok since Recall must be able to reach you."
- "For the full data flow, see `backend/examples/06_recall_meeting/WALKTHROUGH.md`."

**Key code lines:**
- [`backend/routers/meeting_bot.py`](backend/routers/meeting_bot.py) — `POST /api/meeting-bot/start`: Recall bot creation with `realtime_endpoints` pointing to our WS endpoint
- [`backend/routers/meeting_bot.py`](backend/routers/meeting_bot.py) — `WS /api/meeting-bot/ws/{session_id}`: Recall connects here; passes socket to `run_recall_bot()`
- [`backend/examples/06_recall_meeting/bot.py`](backend/examples/06_recall_meeting/bot.py) — `RecallFrameSerializer.deserialize()`: decodes Recall JSON events → `InputAudioRawFrame`
- [`backend/examples/06_recall_meeting/bot.py`](backend/examples/06_recall_meeting/bot.py) — `RecallFrameSerializer.serialize()`: encodes TTS audio frames → JSON for any listening client
- [`web-app/src/components/RecallMeeting.tsx`](web-app/src/components/RecallMeeting.tsx) — meeting URL input, status poll, Firebase transcript panel

**Show:** `realtime_endpoints` config in `app.py`, `RecallFrameSerializer` class (both methods) in `bot.py`, Firebase transcript panel in `RecallMeeting.tsx`.

### Step 8c: Live Demo
**Talk track:**
- "I've got a Zoom meeting open. Let's send our bot in..."
- Enter the meeting URL, click start
- Bot joins the Zoom call
- Have a conversation in the meeting with the bot
- "Our Pipecat bot just joined a Zoom call, listened, and responded — without us needing to build any Zoom integration ourselves."

**Show:** Zoom meeting with bot participant, live conversation.

---

## 9. Example 07: Human Avatar — Tavus (iframe) (2 min)

**On screen:** Web app → Example 07 + `TavusAvatar.tsx` + `bot.py`

### Step 9a: New API Keys
**Talk track:**
- "Now let's give our bot a face. We'll use Tavus to generate a real-time video avatar."
- "Two new keys:"
  - **Tavus API Key** — "Go to platform.tavus.io, grab your API key"
  - **Tavus Replica ID** — "In the Tavus dashboard, select or create a replica — that's the face your bot will use — and copy the ID"
- "Everything else carries over."

**Show:** Tavus dashboard, replica selection.

### Step 9b: Code Walkthrough
**Talk track:**
- "`TavusTransport` replaces `DailyTransport` — that's the only pipeline change. No Daily room needed; Tavus creates the conversation room internally."
- "The backend calls the Tavus API, gets back a `conversation_url`, and passes it to the bot. The frontend embeds it in a plain `<iframe>`."
- "Tavus handles WebRTC, video rendering, and UI entirely inside the iframe. One transport swap, full video avatar."

**Show:** `bot.py` transport swap, backend route creating the Tavus conversation, `TavusAvatar.tsx` iframe embed.

### Step 9c: Live Demo
**Talk track:**
- "Let's run it..."
- Click "Start Avatar" — avatar appears inside the iframe after ~5–10 seconds
- Have a conversation — avatar speaks with lip sync
- "A realistic human avatar, in real-time, with just a few lines of code."

**Show:** Web app Example 07, live conversation with Tavus avatar in iframe.

---

## 10. Example 08: Human Avatar — Tavus (Custom WebRTC) (2 min)

**On screen:** Web app → Example 08 + `TavusAvatarWebRTC.tsx`

### Step 10a: The Difference
**Talk track:**
- "The Tavus `conversation_url` is actually a Daily.co room — `tavus.daily.co/...`. Example 07 put it in an iframe. Now let's own the video element ourselves."
- "We use `@daily-co/daily-js` to join that room headlessly — no iframe, no Daily UI. When the avatar's video track becomes active, we attach it to a plain `<video>` element."
- "Same Pipecat bot, same Tavus conversation. Only the frontend changes."

**On-screen notes:**
- `Daily.createCallObject()` — headless, no iframe
- `.join({ url: conversation_url })` — joins the Tavus Daily.co room
- `"track-started"` event → `new MediaStream([track])` → `<video ref={videoRef}>`
- Connection info strip exposes each WebRTC step live

### Step 10b: Live Demo
**Talk track:**
- "Watch the connection info strip as it joins..."
- SDP exchange → ICE → avatar participant joins → video track active
- Avatar appears in the custom `<video>` element
- Have a conversation
- "Full UI control — no Tavus chrome, no iframe sandbox restrictions."

**Show:** Web app Example 08, connection info strip, custom `<video>` element, live conversation.

---

## 11. Examples 09-10: Code Walkthrough (3 min)

**On screen:** Code editor only — no live demos

### Step 11a: HeyGen Avatar (Example 09)
**Talk track:**
- "We just saw Tavus. But Pipecat also supports HeyGen as an avatar provider."
- "The code looks almost identical — you swap `TavusTransport` for `HeyGenTransport`, update the API key, and you're done."
- "I'm not going to run this live, but here's the code side by side so you can see how modular Pipecat is."
- "If you want to try it, you'll need a HeyGen API key from app.heygen.com."

**Show:** Side-by-side code comparison of Tavus vs HeyGen setup.

### Step 11b: Advanced Use Cases (Example 10)
**Talk track:**
- "Finally, let me show you some advanced patterns you can build with Pipecat. These are all in the repo as standalone samples."

**10b-i: Multi-Model Customer Support Agent**
- "Here's a customer support bot that routes simple questions to a fast, cheap model and complex questions to a powerful one. It uses `LLMSwitcher` with automatic classification."

**Show:** Routing logic code.

**10b-ii: Travel Agent**
- "Here's a travel agent that combines multiple tools — calendar, flight search, hotel search — in a multi-turn conversation."

**Show:** Multi-tool registration code.

**10b-iii: Recall + Map Visualization**
- "This one joins a meeting via Recall, extracts location mentions from the conversation, and plots them on a live map."

**Show:** Location extraction + map rendering code.

**10b-iv: Producer/Consumer**
- "And this one shows how to scale — one producer pipeline feeding frames to multiple consumer pipelines. Useful for broadcasting or multi-tenant setups."

**Show:** Producer/consumer architecture code.

**Talk track:**
- "All of these are in the repo for you to explore. They're more advanced, but they show what's possible when you combine Pipecat's building blocks."

---

## 12. Outro (1 min)

**On screen:** Repo landing page / summary slide

**Talk track:**
- "So that's Pipecat. We went from a 30-line voice bot to a full-featured AI assistant with:"
  - "Tool calling for real-world actions"
  - "Real-time UI updates via Firebase"
  - "Phone calls over PSTN via Twilio"
  - "Mobile apps over WebSocket"
  - "Meeting bots via Recall.ai"
  - "Human avatars with Tavus"
- "And we barely scratched the surface — check out the advanced examples in the repo."
- "All the code is open source, link in the description. Star the repo if you found this useful."
- "Thanks for watching, and let me know in the comments what you'd build with Pipecat."

**Show:** Repo URL, Pipecat links, subscribe/like prompt.
