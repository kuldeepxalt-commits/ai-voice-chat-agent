"""
Serenova AI — Voice Agent
Orchestrates the full voice conversation pipeline: STT → AI → TTS.
"""

import logging
from speech_to_text import transcribe_audio
from ai_chat_engine import generate_response, generate_response_stream
from text_to_speech import generate_voice, generate_voice_stream

logger = logging.getLogger(__name__)


def _whisper_lang_code(language: str) -> str | None:
    language = (language or "en").lower()
    if language == "hi":
        return "hi"
    if language == "en":
        return "en"
    return None


async def process_voice_input(
    audio_bytes: bytes,
    voice: str = "female_default",
    conversation_id: str | None = None,
    file_extension: str = ".wav",
    language: str = "en",
    user_id: int | None = None,
    wellbeing: dict | None = None,
) -> tuple[bytes, str, str, str]:
    """
    End-to-end voice processing pipeline.

    Flow: User audio → STT → AI response → TTS → Voice response

    Args:
        audio_bytes: Raw audio data from user
        voice: Voice preset for the response
        conversation_id: Optional conversation ID for context
        file_extension: Audio file format

    Returns:
        Tuple of (audio_response_bytes, transcribed_text, ai_response_text, conversation_id)
    """
    logger.info(f"Processing voice input: {len(audio_bytes)} bytes, voice={voice}, ext={file_extension}")
    if len(audio_bytes) < 100:
        logger.warning("Empty or very small audio received, skipping...")
        return b"", "", "", conversation_id or ""

    # Step 1: Speech-to-Text
    try:
        logger.info("Step 1: Transcribing audio...")
        transcribed_text = await transcribe_audio(
            audio_bytes,
            file_extension,
            whisper_language=_whisper_lang_code(language),
        )
        logger.info(f"Step 1 result: '{transcribed_text}'")
    except Exception as e:
        logger.error(f"Step 1 (STT) Failed: {e}")
        raise

    if not transcribed_text.strip():
        # If no speech detected, return a gentle prompt
        logger.info("No speech detected in audio.")
        fallback_text = "I couldn't quite hear you. Could you try speaking again? I'm here and ready to listen."
        fallback_audio = await generate_voice(fallback_text, voice)
        return fallback_audio, "", fallback_text, conversation_id or ""

    # Step 2: AI Response Generation
    try:
        logger.info("Step 2: Generating AI response (voice mode)...")
        ai_response_text, conv_id = await generate_response(
            transcribed_text,
            conversation_id,
            mode="voice",
            user_id=user_id,
            language=language,
            wellbeing=wellbeing,
        )
        logger.info(f"Step 2 result: '{ai_response_text[:100]}...'")
    except Exception as e:
        logger.error(f"Step 2 (AI) Failed: {e}")
        raise

    # Step 3: Text-to-Speech
    try:
        logger.info("Step 3: Generating voice response...")
        audio_response = await generate_voice(ai_response_text, voice)
        logger.info(f"Step 3 result: {len(audio_response)} bytes audio")
        return audio_response, transcribed_text, ai_response_text, conv_id
    except Exception as e:
        logger.error(f"Step 3 (TTS) Failed: {e}")
        raise


import asyncio
import base64
import json
from sqlalchemy.ext.asyncio import AsyncSession
from database import Conversation, async_session

async def handle_websocket_voice(
    websocket,
    voice: str = "female_default",
    language: str = "en",
    user_id: int | None = None,
    wellbeing: dict | None = None,
):
    """
    Handle a WebSocket voice conversation session with streaming and interruption.
    """
    conversation_id = None
    current_session_id = 0
    active_tasks = set()

    async def save_to_db(transcribed, ai_text, cid):
        async with async_session() as session:
            conv = Conversation(
                conversation_id=cid,
                channel="voice",
                user_id=user_id,
                message=transcribed,
                ai_response=ai_text,
            )
            session.add(conv)
            await session.commit()

    try:
        while True:
            # wait for next audio segment
            audio_data = await websocket.receive_bytes()
            if not audio_data: continue

            # Interruption: Cancel existing tasks
            current_session_id += 1
            for task in active_tasks:
                task.cancel()
            active_tasks.clear()

            # Start new processing task
            this_session = current_session_id
            
            async def run_pipeline(session_id, data, cid):
                nonlocal conversation_id
                try:
                    # Step 1: Transcribe (Fastest part usually)
                    transcribed = await transcribe_audio(
                        data,
                        ".webm",
                        whisper_language=_whisper_lang_code(language),
                    )
                    if not transcribed.strip(): return

                    # Step 2 & 3: Stream AI -> Stream TTS
                    full_ai_response = ""
                    async for sentence, new_cid in generate_response_stream(
                        transcribed,
                        cid,
                        mode="voice",
                        user_id=user_id,
                        language=language,
                        wellbeing=wellbeing,
                    ):
                        if session_id != current_session_id: return # Abort!
                        
                        conversation_id = new_cid
                        full_ai_response += sentence + " "
                        
                        # Stream TTS for this sentence
                        async for chunk in generate_voice_stream(sentence, voice):
                            if session_id != current_session_id: return # Abort!
                            
                            audio_b64 = base64.b64encode(chunk).decode("utf-8")
                            await websocket.send_text(json.dumps({
                                "audio_b64": audio_b64,
                                "status": "streaming"
                            }))
                    
                    # Final metadata and db save
                    if session_id == current_session_id:
                        await websocket.send_text(json.dumps({
                            "transcribed": transcribed,
                            "ai_response": full_ai_response.strip(),
                            "conversation_id": conversation_id,
                            "status": "success"
                        }))
                        asyncio.create_task(save_to_db(transcribed, full_ai_response.strip(), conversation_id))

                except asyncio.CancelledError:
                    logger.info(f"Session {session_id} interrupted.")
                except Exception as e:
                    logger.error(f"Pipeline error: {e}")
                    await websocket.send_text(json.dumps({"error": str(e)}))

            t = asyncio.create_task(run_pipeline(this_session, audio_data, conversation_id))
            active_tasks.add(t)
            t.add_done_callback(active_tasks.discard)

    except Exception as e:
        logger.error(f"WebSocket Error: {e}")
        for task in active_tasks: task.cancel()
