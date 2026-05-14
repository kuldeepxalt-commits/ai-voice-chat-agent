"""
Serenova AI — Calm Assistant Backend
Main FastAPI application with all endpoints.

Run with: python3 -m uvicorn main:app --reload --port 8000
"""

import logging
from contextlib import asynccontextmanager
# ─── Integration testing: JWT off (no /auth routes, Bearer token ignored) ───
JWT_AUTH_DISABLED = True

from fastapi import (
    FastAPI,
    WebSocket,
    WebSocketDisconnect,
    UploadFile,
    File,
    Form,
    Depends,
    Query,
    HTTPException,
    status,
)
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response, FileResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from config import get_settings
from database import init_db, get_db, Conversation
from models import (
    ChatRequest,
    ChatResponse,
    VoiceResponseRequest,
    VoiceListResponse,
    MeditationRequest,
    MeditationResponse,
    HealthResponse,
    wellbeing_snapshot_from_json,
    wellbeing_to_prompt_dict,
)
from ai_chat_engine import generate_response, generate_meditation
from text_to_speech import generate_voice, list_available_voices
from voice_agent import process_voice_input, handle_websocket_voice

# JWT (re-enable for production — set JWT_AUTH_DISABLED = False and uncomment below)
# from database import User
# from models import UserCreate, UserLogin, UserResponse, Token
# from auth import (
#     hash_password,
#     verify_password,
#     create_access_token,
#     get_current_user,
#     decode_access_token,
# )

# ──────────────────────────────────────────────────────────────
#  Logging
# ──────────────────────────────────────────────────────────────

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s │ %(name)-20s │ %(levelname)-7s │ %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("serenova")


# ──────────────────────────────────────────────────────────────
#  App Lifecycle
# ──────────────────────────────────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup and shutdown events."""
    logger.info("🧘 Serenova AI starting up...")
    await init_db()
    logger.info("✅ Database initialized")
    logger.info("🌸 Serenova AI is ready — bringing calm to the world")
    yield
    logger.info("🌙 Serenova AI shutting down gracefully...")


# ──────────────────────────────────────────────────────────────
#  FastAPI App
# ──────────────────────────────────────────────────────────────

app = FastAPI(
    title="Serenova AI — Calm Assistant",
    description=(
        "AI-powered stress relief chat and voice meditation agent. "
        "Your personal meditation coach that helps you breathe, relax, and find calm."
    ),
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)

# CORS — allow mobile app access
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Serve static files from the 'static' directory
app.mount("/static", StaticFiles(directory="static"), name="static")

@app.get("/", include_in_schema=False)
async def serve_index():
    return FileResponse("static/index.html")


# ══════════════════════════════════════════════════════════════
#  HEALTH CHECK
# ══════════════════════════════════════════════════════════════

@app.get("/health", response_model=HealthResponse, tags=["System"])
async def health_check():
    """Check if the service is running."""
    return HealthResponse()


# ══════════════════════════════════════════════════════════════
#  AUTHENTICATION — commented out during integration testing (JWT_AUTH_DISABLED)
# ══════════════════════════════════════════════════════════════
#
# @app.post("/auth/register", response_model=Token, tags=["Authentication"])
# async def register(...):
#     ...
#
# @app.post("/auth/login", response_model=Token, tags=["Authentication"])
# async def login(...):
#     ...


def _normalize_language(lang: str | None) -> str:
    s = (lang or get_settings().default_chat_language or "en").lower()
    return s if s in ("en", "hi") else "en"


# ══════════════════════════════════════════════════════════════
#  TEXT CHAT
# ══════════════════════════════════════════════════════════════

@app.post("/chat", response_model=ChatResponse, tags=["Chat"])
async def chat(request: ChatRequest):
    """
    Text chat with the AI meditation coach.

    JWT disabled for integration testing — all chats are anonymous (`user_id` null).
    Set `language` to `hi` for Hindi replies, `en` for English (or use DEFAULT_CHAT_LANGUAGE in .env).
    Optional `wellbeing` object: digital wellbeing snapshot from your app.
    """
    logger.info(f"Chat request: '{request.message[:50]}...'")

    lang = _normalize_language(request.language)
    wb = wellbeing_to_prompt_dict(request.wellbeing) if request.wellbeing else None
    response_text, conversation_id = await generate_response(
        user_message=request.message,
        conversation_id=request.conversation_id,
        mode="text",
        user_id=None,
        language=lang,
        wellbeing=wb,
    )

    return ChatResponse(
        response=response_text,
        conversation_id=conversation_id,
    )


# ══════════════════════════════════════════════════════════════
#  VOICE RESPONSE (Text → Speech)
# ══════════════════════════════════════════════════════════════

@app.post("/voice-response", tags=["Voice"])
async def voice_response(request: VoiceResponseRequest):
    """
    Convert text to speech using the selected voice.

    Returns MP3 audio bytes.
    Use the /voices endpoint to see available voice presets.
    """
    logger.info(f"Voice response: voice='{request.voice}', text_len={len(request.text)}")

    audio_bytes = await generate_voice(
        text=request.text,
        voice=request.voice,
    )

    return Response(
        content=audio_bytes,
        media_type="audio/mpeg",
        headers={
            "Content-Disposition": 'attachment; filename="serenova_response.mp3"',
        },
    )


# ══════════════════════════════════════════════════════════════
#  VOICE CHAT (Audio → AI → Audio)
# ══════════════════════════════════════════════════════════════

@app.post("/voice-chat", tags=["Voice"])
async def voice_chat(
    audio: UploadFile = File(..., description="Audio file (WAV, MP3, WebM)"),
    voice: str = Form(default="female_default", description="Voice preset"),
    conversation_id: str = Form(default=None, description="Conversation ID"),
    language: str = Form(
        default="en",
        description="en or hi — STT + AI reply language",
    ),
    wellbeing_json: str | None = Form(
        None,
        description="Optional JSON string: same fields as ChatRequest.wellbeing (digital wellbeing snapshot)",
    ),
):
    """
    Send an audio file and receive an AI voice response.

    Flow: Your audio → Transcription → AI response → Voice synthesis

    JWT disabled for integration testing — voice history is anonymous (`user_id` null).
    Use `language=hi` for Hindi speech and Hindi replies.
    Optional `wellbeing_json`: pass your app's wellbeing metrics as a JSON object string.
    """
    logger.info(f"Voice chat: file={audio.filename}, voice={voice}, language={language}")

    audio_bytes = await audio.read()

    # Determine file extension
    ext = ".wav"
    if audio.filename:
        ext = "." + audio.filename.rsplit(".", 1)[-1] if "." in audio.filename else ".wav"

    lang = _normalize_language(language)
    wb_dict = None
    if wellbeing_json and wellbeing_json.strip():
        try:
            snap = wellbeing_snapshot_from_json(wellbeing_json.strip())
            wb_dict = wellbeing_to_prompt_dict(snap)
        except ValueError as e:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=str(e),
            ) from e

    audio_response, transcribed, ai_text, conv_id = await process_voice_input(
        audio_bytes=audio_bytes,
        voice=voice,
        conversation_id=conversation_id,
        file_extension=ext,
        language=lang,
        user_id=None,
        wellbeing=wb_dict,
    )

    return Response(
        content=audio_response,
        media_type="audio/mpeg",
        headers={
            "Content-Disposition": 'attachment; filename="serenova_voice_response.mp3"',
            "X-Transcribed-Text": transcribed[:200] if transcribed else "",
            "X-AI-Response": ai_text[:200] if ai_text else "",
            "X-Conversation-ID": conv_id or "",
        },
    )


# ══════════════════════════════════════════════════════════════
#  GUIDED MEDITATION
# ══════════════════════════════════════════════════════════════

@app.post("/meditation", response_model=MeditationResponse, tags=["Meditation"])
async def create_meditation(request: MeditationRequest):
    """
    Generate a personalized guided meditation session.

    Choose a duration (1-30 minutes) and focus area.

    Focus areas:
    - stress_relief
    - anxiety_calming
    - sleep
    - focus
    - self_compassion
    - morning
    """
    logger.info(f"Meditation request: duration={request.duration}min, focus={request.focus}")

    meditation_text = await generate_meditation(
        duration=request.duration,
        focus=request.focus,
    )

    # If voice requested, generate audio too
    has_audio = False
    if request.voice:
        has_audio = True
        # Audio would be generated and stored/streamed
        # For now, we indicate it's available

    return MeditationResponse(
        meditation_text=meditation_text,
        duration=request.duration,
        focus=request.focus,
        has_audio=has_audio,
    )


@app.post("/meditation/audio", tags=["Meditation"])
async def create_meditation_audio(request: MeditationRequest):
    """
    Generate a guided meditation and return it as audio.

    Same as /meditation but returns MP3 audio instead of text.
    """
    logger.info(f"Meditation audio: duration={request.duration}min, focus={request.focus}")

    # Generate meditation text
    meditation_text = await generate_meditation(
        duration=request.duration,
        focus=request.focus,
    )

    # Convert to speech
    voice = request.voice or "female_default"
    audio_bytes = await generate_voice(
        text=meditation_text,
        voice=voice,
    )

    return Response(
        content=audio_bytes,
        media_type="audio/mpeg",
        headers={
            "Content-Disposition": 'attachment; filename="serenova_meditation.mp3"',
            "X-Duration": str(request.duration),
            "X-Focus": request.focus,
        },
    )


# ══════════════════════════════════════════════════════════════
#  VOICES
# ══════════════════════════════════════════════════════════════

@app.get("/voices", response_model=VoiceListResponse, tags=["Voice"])
async def get_voices():
    """List all available voice presets for meditation guidance."""
    voices = list_available_voices()
    return VoiceListResponse(voices=voices)


# ══════════════════════════════════════════════════════════════
#  REAL-TIME VOICE (WebSocket)
# ══════════════════════════════════════════════════════════════

@app.websocket("/voice")
async def websocket_voice_agent(
    websocket: WebSocket,
    voice: str = Query("female_default"),
    language: str = Query(
        "en",
        description="en or hi for Whisper + AI reply language",
    ),
    # token: disabled during JWT_AUTH_DISABLED integration phase
    # token: str | None = Query(None, description="JWT from /auth/login"),
    wellbeing_json: str | None = Query(
        None,
        description="URL-encoded JSON object (wellbeing snapshot); keep small",
    ),
):
    """
    Real-time voice meditation agent via WebSocket.

    Protocol:
    1. Connect to ws://host:port/voice?voice=female_default&language=hi&wellbeing_json=<optional>
    2. Send raw audio bytes (WAV format)
    3. Receive MP3 audio response bytes
    4. Receive JSON metadata text message

    Each exchange is one turn of conversation.
    """
    user_id = None  # JWT disabled for integration testing

    wellbeing_dict = None
    if wellbeing_json and wellbeing_json.strip():
        if len(wellbeing_json) > 8000:
            await websocket.close(code=1008, reason="wellbeing_json too large")
            return
        try:
            snap = wellbeing_snapshot_from_json(wellbeing_json.strip())
            wellbeing_dict = wellbeing_to_prompt_dict(snap)
        except ValueError as e:
            await websocket.close(code=1008, reason=str(e)[:200])
            return

    lang = _normalize_language(language)
    await websocket.accept()
    logger.info(f"🎙️ Voice WebSocket connected: voice={voice}, language={lang}, user_id={user_id}")

    try:
        await handle_websocket_voice(
            websocket,
            voice=voice,
            language=lang,
            user_id=user_id,
            wellbeing=wellbeing_dict,
        )

    except WebSocketDisconnect:
        logger.info("🎙️ Voice WebSocket disconnected")

    except Exception as e:
        logger.error(f"🎙️ Voice WebSocket error: {e}")
        try:
            await websocket.close(code=1011, reason=str(e))
        except Exception:
            pass


# ══════════════════════════════════════════════════════════════
#  CONVERSATION HISTORY
# ══════════════════════════════════════════════════════════════

@app.get("/conversations", tags=["Chat"])
async def get_conversations(
    db: AsyncSession = Depends(get_db),
    channel: str | None = Query(
        None,
        description="Filter by channel: 'text' or 'voice' (omit for both)",
    ),
):
    """
    Recent messages (integration testing: no JWT — returns latest across all users).

    When JWT is re-enabled, filter by authenticated user again.
    """
    stmt = select(Conversation).order_by(Conversation.timestamp.desc()).limit(50)
    if channel in ("text", "voice"):
        stmt = stmt.where(Conversation.channel == channel)
    result = await db.execute(stmt)
    conversations = result.scalars().all()

    return {
        "conversations": [
            {
                "id": c.id,
                "user_id": c.user_id,
                "conversation_id": c.conversation_id,
                "channel": c.channel,
                "message": c.message,
                "ai_response": c.ai_response,
                "timestamp": c.timestamp.isoformat(),
            }
            for c in conversations
        ]
    }


# ──────────────────────────────────────────────────────────────
#  Run directly
# ──────────────────────────────────────────────────────────────

if __name__ == "__main__":
    import uvicorn

    settings = get_settings()
    uvicorn.run(
        "main:app",
        host=settings.host,
        port=settings.port,
        reload=settings.debug,
    )
