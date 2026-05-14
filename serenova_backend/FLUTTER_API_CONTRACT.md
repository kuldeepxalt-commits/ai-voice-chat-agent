# SERENOVA AI - FLUTTER API CONTRACT

This contract defines integration details for Flutter clients.

Base URL (dev):
- `http://localhost:8000`

OpenAPI docs:
- `GET /docs`
- `GET /redoc`

## 1. Authentication

Enabled endpoints:
- `POST /auth/register` — body: `{ "email", "name", "password" }` → `{ "access_token", "token_type", "user" }`
- `POST /auth/login` — body: `{ "email", "password" }` → same token shape

Optional auth on chat/voice:
- Send header `Authorization: Bearer <access_token>` on `POST /chat`, `POST /voice-chat`, and `GET /conversations`.
- When logged in, message history is stored and loaded **only for that user** (no mixing between accounts).
- Without a token, history is **anonymous** (`user_id` null) and is separate from any logged-in user.

WebSocket voice:
- Pass the same JWT as query param: `token=<access_token>` (browsers cannot set WebSocket headers easily).

Environment:
- `DEFAULT_CHAT_LANGUAGE` — `en` or `hi` when the client omits `language`.

## 2. REST Endpoints

## 2.1 Health Check

### Request
- Method: `GET`
- Path: `/health`

### Response `200 application/json`
```json
{
  "status": "healthy",
  "version": "1.0.0",
  "service": "Serenova AI Calm Assistant"
}
```

Schema:
```json
{
  "type": "object",
  "required": ["status", "version", "service"],
  "properties": {
    "status": { "type": "string", "example": "healthy" },
    "version": { "type": "string", "example": "1.0.0" },
    "service": { "type": "string", "example": "Serenova AI Calm Assistant" }
  }
}
```

## 2.2 Chat

### Request
- Method: `POST`
- Path: `/chat`
- Content-Type: `application/json`

Body:
```json
{
  "message": "I am feeling stressed",
  "conversation_id": "optional-conversation-id",
  "language": "en",
  "wellbeing": {
    "mood_1_to_5": 3,
    "stress_1_to_5": 4,
    "sleep_hours_last_night": 5.5,
    "screen_time_minutes_today": 240,
    "context_note": "Heavy work day",
    "focus_mode_on": true
  }
}
```

- `language`: `"en"` (English replies) or `"hi"` (Hindi replies). Omit to use server `DEFAULT_CHAT_LANGUAGE`.
- `wellbeing` (optional): snapshot from your digital wellbeing layer. Validated fields include `mood_1_to_5`, `stress_1_to_5`, `sleep_quality_1_to_5`, `sleep_hours_last_night`, `screen_time_minutes_today`, `movement_minutes_today`, `mindful_minutes_today`, `notifications_count_today`, `context_note`. **Extra keys are allowed** (e.g. app-specific metrics). Max ~6KB JSON. The coach uses this to personalize like a real human — it should not read stats back as a boring list.

**Conversation memory (server-side):** When you send the same `conversation_id` (and same auth: logged-in vs anonymous), the backend loads the **latest N** stored turns for that thread only (`CONVERSATION_HISTORY_TURNS` in `.env`, default 12). Each old message is **trimmed** if very long (`CONVERSATION_HISTORY_MAX_CHARS_PER_MESSAGE`). The model sees: system prompt → fixed opener → prior user/assistant pairs → **current** user message. Always return `conversation_id` from the API and send it on the next request so memory stays attached to that thread.

Request schema:
```json
{
  "type": "object",
  "required": ["message"],
  "properties": {
    "message": {
      "type": "string",
      "minLength": 1,
      "maxLength": 2000
    },
    "conversation_id": {
      "type": ["string", "null"]
    }
  }
}
```

### Response `200 application/json`
```json
{
  "response": "Let's slow down and take one deep breath together.",
  "conversation_id": "7ce6c1d3-7f61-4f0f-9d01-9895f4f0f0b3"
}
```

Response schema:
```json
{
  "type": "object",
  "required": ["response", "conversation_id"],
  "properties": {
    "response": { "type": "string" },
    "conversation_id": { "type": "string" }
  }
}
```

Error:
- `503` when provider path fails critically

```json
{
  "detail": "Chat service is temporarily unavailable. Please try again."
}
```

## 2.3 Voice Response (Text -> Speech)

### Request
- Method: `POST`
- Path: `/voice-response`
- Content-Type: `application/json`

Body:
```json
{
  "text": "Take a deep breath and relax your shoulders.",
  "voice": "female_default"
}
```

Request schema:
```json
{
  "type": "object",
  "required": ["text"],
  "properties": {
    "text": {
      "type": "string",
      "minLength": 1,
      "maxLength": 5000
    },
    "voice": {
      "type": "string",
      "default": "female_default"
    }
  }
}
```

### Response `200 audio/mpeg`
- Body: MP3 bytes
- Headers:
  - `Content-Disposition: attachment; filename="serenova_response.mp3"`

Error:
- `503`

```json
{
  "detail": "Voice service is temporarily unavailable. Check TTS configuration and try again."
}
```

## 2.4 Voice Chat (Audio -> AI -> Audio)

### Request
- Method: `POST`
- Path: `/voice-chat`
- Content-Type: `multipart/form-data`

Form fields:
- `audio` (required, file): WAV/MP3/WebM
- `voice` (optional, string, default `female_default`)
- `conversation_id` (optional, string)
- `language` (optional, `en` or `hi`, default `en`) — Whisper language + Hindi/English AI replies
- `wellbeing_json` (optional string) — JSON object with the same shape as `ChatRequest.wellbeing` (stringify in Flutter and send as form field)

Example curl:
```bash
curl -X POST http://localhost:8000/voice-chat \
  -F "audio=@sample.wav" \
  -F "voice=female_default" \
  -F "conversation_id=abc123"
```

### Response `200 audio/mpeg`
- Body: MP3 bytes
- Headers:
  - `Content-Disposition: attachment; filename="serenova_voice_response.mp3"`
  - `X-Transcribed-Text: <string up to 200 chars>`
  - `X-AI-Response: <string up to 200 chars>`
  - `X-Conversation-ID: <string>`

Error:
- `503`

```json
{
  "detail": "Voice chat is temporarily unavailable. Verify speech recognition and voice synthesis providers are configured."
}
```

## 2.5 Meditation (Text)

### Request
- Method: `POST`
- Path: `/meditation`
- Content-Type: `application/json`

Body:
```json
{
  "duration": 5,
  "focus": "stress_relief",
  "voice": "female_default"
}
```

Request schema:
```json
{
  "type": "object",
  "properties": {
    "duration": { "type": "integer", "minimum": 1, "maximum": 30, "default": 5 },
    "focus": {
      "type": "string",
      "enum": ["stress_relief", "anxiety_calming", "sleep", "focus", "self_compassion", "morning"],
      "default": "stress_relief"
    },
    "voice": { "type": ["string", "null"] }
  }
}
```

### Response `200 application/json`
```json
{
  "meditation_text": "Find a comfortable position and gently close your eyes...",
  "duration": 5,
  "focus": "stress_relief",
  "has_audio": true,
  "audio_url": null
}
```

## 2.6 Meditation Audio

### Request
- Method: `POST`
- Path: `/meditation/audio`
- Content-Type: `application/json`

Body is same as `/meditation`.

### Response `200 audio/mpeg`
- Headers:
  - `Content-Disposition: attachment; filename="serenova_meditation.mp3"`
  - `X-Duration: <duration>`
  - `X-Focus: <focus>`

## 2.7 Voices

### Request
- Method: `GET`
- Path: `/voices`

### Response `200 application/json`
```json
{
  "voices": [
    {
      "preset_id": "female_default",
      "voice_id": "EXAVITQu4vr4xnSDxMaL",
      "name": "Sarah - Warm and Soothing",
      "description": "A warm, soothing female voice perfect for meditation"
    }
  ]
}
```

Schema:
```json
{
  "type": "object",
  "required": ["voices"],
  "properties": {
    "voices": {
      "type": "array",
      "items": {
        "type": "object",
        "required": ["preset_id", "voice_id", "name", "description"],
        "properties": {
          "preset_id": { "type": "string" },
          "voice_id": { "type": "string" },
          "name": { "type": "string" },
          "description": { "type": "string" }
        }
      }
    }
  }
}
```

## 2.8 Conversations

### Request
- Method: `GET`
- Path: `/conversations`
- Query (optional): `channel=text` or `channel=voice` to list only that thread type

Text chat and voice chat use the **same** `conversation_id` field from the API, but the server stores **separate memory** per `channel`. A voice reply will not appear as context for text chat, and vice versa.

### Response `200 application/json`
```json
{
  "conversations": [
    {
      "id": 1,
      "conversation_id": "abc123",
      "user_id": 1,
      "channel": "text",
      "message": "I feel anxious",
      "ai_response": "Let's slow down and breathe together.",
      "timestamp": "2026-03-14T10:15:00.000000"
    }
  ]
}
```

## 3. WebSocket Contract

## 3.1 Current Implemented Voice Socket

- URL: `ws://localhost:8000/voice?voice=female_default&language=hi&token=<jwt_optional>&wellbeing_json=<url_encoded_json>`
- Message direction:
  - Client -> Server: binary audio bytes (recommended WAV chunks/turns)
  - Server -> Client: text messages containing JSON payload

Streaming message schema (server to client):
```json
{
  "audio_b64": "<base64 audio chunk>",
  "status": "streaming"
}
```

Final message schema:
```json
{
  "transcribed": "user speech text",
  "ai_response": "assistant full response",
  "conversation_id": "conversation id",
  "status": "success"
}
```

Error message:
```json
{
  "error": "error message"
}
```

## 3.2 Planned Unified Socket

Planned target for frontend simplification:
- `wss://your-api/ws`
- Supports both text and voice events in one protocol

Status:
- Not yet implemented in current backend.

## 4. Flutter Integration Notes

- For JSON endpoints use `http`/`dio`.
- For audio endpoints read bytes and play with `just_audio` or equivalent.
- For `/voice-chat`, build multipart requests with binary file bytes.
- Read metadata from response headers (`X-Transcribed-Text`, `X-AI-Response`, `X-Conversation-ID`).
- For WebSocket, handle reconnect and keepalive.

## 5. Error Handling Rules (Client)

- `200`: success
- `422`: input validation issue
- `503`: temporary provider/service outage, show retry UI
- `5xx`: generic backend failure, log and retry

Recommended user messaging:
- "Service is busy, please try again in a moment."

## 6. Versioning

Current API version in app metadata:
- `1.0.0`

Recommendation:
- Add explicit URL versioning in production (`/api/v1/...`).
