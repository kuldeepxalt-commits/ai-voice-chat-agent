"""
Serenova AI — Text-to-Speech
ElevenLabs TTS with multi-voice architecture.
"""

import logging
from elevenlabs import ElevenLabs
from config import get_settings
from models import VoicePreset

logger = logging.getLogger(__name__)

# Lazy-loaded ElevenLabs client
_eleven_client: ElevenLabs | None = None


def _get_client() -> ElevenLabs:
    """Lazy-load the ElevenLabs client."""
    global _eleven_client
    if _eleven_client is None:
        settings = get_settings()
        if not settings.elevenlabs_api_key:
            raise RuntimeError(
                "ElevenLabs API key not configured. "
                "Set ELEVENLABS_API_KEY in your .env file."
            )
        _eleven_client = ElevenLabs(api_key=settings.elevenlabs_api_key)
        logger.info("ElevenLabs client initialized")
    return _eleven_client


def _resolve_voice_id(voice_preset: str) -> str:
    """
    Resolve a friendly voice preset name to an ElevenLabs voice ID.

    Args:
        voice_preset: One of: female_default, female_calm, male_deep, male_soft
                      OR a raw ElevenLabs voice ID.

    Returns:
        ElevenLabs voice ID string
    """
    settings = get_settings()
    presets = settings.voice_presets

    if voice_preset in presets:
        return presets[voice_preset]["voice_id"]

    # If it looks like a raw voice ID, use it directly
    logger.warning(f"Unknown voice preset '{voice_preset}', using as raw voice ID")
    return voice_preset


async def generate_voice(
    text: str,
    voice: str = "female_default",
) -> bytes:
    """
    Generate speech audio from text using ElevenLabs.

    Args:
        text: Text to convert to speech
        voice: Voice preset name or raw ElevenLabs voice ID

    Returns:
        MP3 audio bytes
    """
    client = _get_client()
    voice_id = _resolve_voice_id(voice)

    logger.info(f"Generating voice: preset='{voice}', voice_id='{voice_id}', text_len={len(text)}")

    try:
        # Generate audio using ElevenLabs
        # Using eleven_turbo_v2_5 for faster response and better free-tier compatibility
        audio_iterator = client.text_to_speech.convert(
            voice_id=voice_id,
            text=text,
            model_id="eleven_turbo_v2_5",
            output_format="mp3_44100_128",
        )

        # Collect all audio chunks into bytes
        audio_chunks = []
        for chunk in audio_iterator:
            audio_chunks.append(chunk)

        audio_bytes = b"".join(audio_chunks)
        logger.info(f"Generated audio: {len(audio_bytes)} bytes")
        return audio_bytes

    except Exception as e:
        error_msg = str(e)
        logger.error(f"TTS generation error: {error_msg}")
        if "401" in error_msg or "Unauthorized" in error_msg:
            logger.error("Check your ELEVENLABS_API_KEY in .env — it may be invalid or quota exhausted.")
        raise RuntimeError(f"Failed to generate voice: {error_msg}") from e


async def generate_voice_stream(
    text: str,
    voice: str = "female_default",
):
    """
    Stream speech audio from text (non-blocking).
    """
    import asyncio
    client = _get_client()
    voice_id = _resolve_voice_id(voice)

    try:
        # ElevenLabs generator is synchronous, so we iterate in a thread
        # to avoid blocking the main event loop.
        def get_iterator():
            return client.text_to_speech.convert(
                voice_id=voice_id,
                text=text,
                model_id="eleven_turbo_v2_5",
                output_format="mp3_44100_128",
            )
        
        audio_iterator = await asyncio.to_thread(get_iterator)
        
        for chunk in audio_iterator:
            yield chunk
            # Yield control back to event loop
            await asyncio.sleep(0)
            
    except Exception as e:
        logger.error(f"Streaming TTS error: {e}")
        yield b""


def list_available_voices() -> list[VoicePreset]:
    """
    Return list of available voice presets.

    Returns:
        List of VoicePreset objects
    """
    settings = get_settings()
    voices = []

    for preset_id, preset_info in settings.voice_presets.items():
        voices.append(
            VoicePreset(
                preset_id=preset_id,
                voice_id=preset_info["voice_id"],
                name=preset_info["name"],
                description=preset_info["description"],
            )
        )

    return voices
