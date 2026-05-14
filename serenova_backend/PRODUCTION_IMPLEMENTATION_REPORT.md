# SERENOVA AI - PRODUCTION IMPLEMENTATION REPORT

## 1. Product Overview

### Goal
Build a human-like AI companion with:
- Real-time chat (streaming)
- Voice conversation (speech to speech)
- Multi-user handling
- Multiple voice personas (target: 8 voices)
- Emotion-aware responses

## 2. System Architecture

```text
Flutter App (UI)
   |
   v
WebSocket + REST API
   |
   v
FastAPI Backend (Core Engine)
   |
   v
AI Orchestrator Layer
   |- Groq (LLM)
   |- STT (Whisper / Deepgram)
   |- ElevenLabs (TTS)
   |
   v
Streaming Response (Text + Audio)
```

## 3. Core Modules

### 3.1 Frontend (Flutter / Antigravity)
Responsibilities:
- Chat UI (messages)
- Voice recording
- Audio playback
- Streaming rendering

Features:
- WebSocket connection
- Mic button + waveform animation
- Real-time message rendering

### 3.2 Backend (FastAPI)
Responsibilities:
- Handle REST API + WebSocket
- Manage users and sessions
- Orchestrate AI pipeline
- Stream responses

### 3.3 AI Layer
| Function | Tool |
|---|---|
| LLM | Groq |
| Speech -> Text | Whisper |
| Text -> Speech | ElevenLabs |

## 4. Multi-User Architecture

Requirement per user:
- Separate memory
- Separate voice preference
- Separate active session

Reference model:

```python
sessions = {
  "user_id_1": {
     "history": [],
     "voice": "female_1",
     "language": "en"
  }
}
```

## 5. Real-Time Streaming System

Why streaming:
- Without streaming: robotic UX
- With streaming: natural human-like UX

Flow:
1. User sends text/audio
2. LLM streams response chunks
3. Backend pushes chunks via WebSocket
4. Frontend renders live

Example:

```python
for chunk in stream_llm(messages):
    await ws.send_json({
        "type": "text_stream",
        "data": chunk
    })
```

## 6. Voice System Design

### Voice Input (STT)
User speaks -> audio upload/stream -> backend -> Whisper -> text

### Voice Output (TTS)
Backend text -> ElevenLabs -> MP3 chunks/bytes -> frontend playback

### Voice Personas
Target: 8 voices total
- 4 female
- 4 male

Example mapping:

```python
VOICE_MAP = {
  "female_1": "Rachel",
  "male_1": "Josh"
}
```

### Language
- Chat: English-first
- Voice: multilingual support (provider dependent)

## 7. Complete Request Flow

### Text Flow
Flutter -> WebSocket/REST -> FastAPI -> session memory -> Groq -> stream chunks -> Flutter UI update

### Voice Flow
Flutter -> audio stream/upload -> FastAPI STT -> Groq -> ElevenLabs TTS -> stream audio -> Flutter playback

## 8. API Design for Flutter

### WebSocket Endpoint
- `wss://your-api/ws` (target endpoint for production text + voice stream protocol)

Request:

```json
{
  "user_id": "123",
  "type": "text",
  "message": "Hello",
  "voice": "female_1"
}
```

Response chunk:

```json
{
  "type": "text_stream",
  "data": "Hello, how are you..."
}
```

### REST Fallback
- `POST /chat`

## 9. Memory System

Purpose:
- Preserve context
- Improve personalization

Approach:
- Keep recent messages (last N turns, e.g., 10)
- Build model input using system prompt + recent history + current user message

## 10. Human-Like Experience (Critical)

Add:
- Short natural responses
- Natural pauses ("...")
- Emotion detection and empathetic tone
- Interrupt support while streaming

Prompt style baseline:
"You are a human-like AI. Speak naturally. Use pauses. Be empathetic."

## 11. Security (Production)

Must add:
- JWT authentication
- Rate limiting
- Strong input validation
- CORS restrictions per domain
- Secrets management via environment variables

## 12. Deployment Plan

Backend:
- Start on Render
- Move to AWS as scale increases

Frontend:
- Flutter mobile app

Docker baseline:

```dockerfile
FROM python:3.10
WORKDIR /app
COPY . .
RUN pip install -r requirements.txt
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0"]
```

## 13. Performance Optimization

Must-have:
- Async FastAPI endpoints
- Streaming enabled by default
- Audio compression and chunking
- Provider timeouts and fallback handling

## 14. Testing Checklist

Functional:
- Chat works
- Voice works
- Multi-user flow works

Performance:
- No lag spikes
- Streaming appears smooth

Reliability:
- Provider failure fallback works
- Endpoint returns predictable errors

## 15. Risks and Fixes

| Problem | Solution |
|---|---|
| Slow response | Groq streaming + timeout tuning |
| Voice delay | Chunked TTS |
| Crash on load | Async architecture + scaling |
| Mixed user data | Strict session isolation keyed by user/session |

## 16. Integration with Antigravity

Integration steps:
1. Keep UI in Antigravity/Flutter
2. Point data layer to FastAPI APIs
3. Connect real-time path over WebSocket

Example:

```javascript
const ws = new WebSocket("wss://your-api/ws");
```

## 17. Final System Summary

```text
User (Flutter / Antigravity UI)
   |
   v
WebSocket API
   |
   v
FastAPI Backend
   |
   v
Session Manager
   |
   v
Groq (LLM)
   |
   v
ElevenLabs (TTS)
   |
   v
Streaming Response
   |
   v
User hears + sees response
```

## 18. Implementation Roadmap

Phase 1 (2-3 days)
- Deploy FastAPI
- Basic chat working

Phase 2 (3-5 days)
- Add streaming
- Add WebSocket

Phase 3 (5-7 days)
- Voice input/output
- Multi-voice support

Phase 4 (advanced)
- Emotion detection
- Interrupt handling
- Personalization

## Current Backend Status Notes

Current implemented endpoints in this repository:
- `GET /health`
- `POST /chat`
- `POST /voice-response`
- `POST /voice-chat`
- `POST /meditation`
- `POST /meditation/audio`
- `GET /voices`
- `GET /conversations`
- `WS /voice` (real-time voice)

Important:
- WebSocket endpoint currently exposed is `/voice` (voice stream).
- Planned unified `/ws` endpoint for combined text + voice protocol can be added as the next implementation step.
