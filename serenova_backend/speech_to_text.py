"""
Serenova AI — Speech-to-Text
Whisper-based speech recognition for voice input.
"""

import os
import tempfile
import logging

logger = logging.getLogger(__name__)

# Lazy-loaded Whisper model
_whisper_model = None


def _check_ffmpeg():
    """Verify that FFmpeg is installed on the system."""
    import subprocess
    try:
        subprocess.run(["ffmpeg", "-version"], capture_output=True, check=True)
        return True
    except (subprocess.CalledProcessError, FileNotFoundError):
        logger.error("CRITICAL: FFmpeg not found on system path! Whisper requires FFmpeg.")
        return False


def _get_model():
    """Lazy-load the Whisper model."""
    global _whisper_model
    if _whisper_model is None:
        if not _check_ffmpeg():
            raise RuntimeError(
                "FFmpeg not found. Please install FFmpeg (e.g., 'brew install ffmpeg' on Mac) "
                "to use voice transcription features."
            )
        
        # FIX: Bypass SSL certificate verification for model download
        import ssl
        ssl._create_default_https_context = ssl._create_unverified_context
        
        import whisper
        from config import get_settings

        settings = get_settings()
        model_size = settings.whisper_model_size
        logger.info(f"Loading Whisper model: {model_size}")
        _whisper_model = whisper.load_model(model_size)
        logger.info("Whisper model loaded successfully")
    return _whisper_model


async def transcribe_audio(
    audio_bytes: bytes,
    file_extension: str = ".wav",
    whisper_language: str | None = None,
) -> str:
    """
    Transcribe audio bytes to text using Whisper.

    Args:
        audio_bytes: Raw audio data
        file_extension: Audio file extension (.wav, .mp3, .webm, etc.)
        whisper_language: Whisper code, e.g. "en", "hi", or None for auto-detect

    Returns:
        Transcribed text string
    """
    # Write audio to a temporary file (Whisper requires a file path)
    tmp_path = None
    try:
        with tempfile.NamedTemporaryFile(
            suffix=file_extension, delete=False
        ) as tmp_file:
            tmp_file.write(audio_bytes)
            tmp_path = tmp_file.name

        model = _get_model()
        transcribe_kw: dict = {"fp16": False}
        if whisper_language:
            transcribe_kw["language"] = whisper_language
        result = model.transcribe(tmp_path, **transcribe_kw)

        text = result.get("text", "").strip()
        logger.info(f"Transcribed: '{text[:80]}...' " if len(text) > 80 else f"Transcribed: '{text}'")
        return text

    except Exception as e:
        logger.error(f"Transcription error: {e}")
        raise RuntimeError(f"Failed to transcribe audio: {e}") from e

    finally:
        # Clean up temp file
        if tmp_path and os.path.exists(tmp_path):
            os.unlink(tmp_path)


async def transcribe_audio_file(
    file_path: str,
    whisper_language: str | None = None,
) -> str:
    """
    Transcribe an audio file from disk.

    Args:
        file_path: Path to the audio file
        whisper_language: Optional Whisper language code (en, hi, ...)

    Returns:
        Transcribed text string
    """
    with open(file_path, "rb") as f:
        audio_bytes = f.read()

    ext = os.path.splitext(file_path)[1]
    return await transcribe_audio(
        audio_bytes, file_extension=ext, whisper_language=whisper_language
    )
