"""
Serenova AI — Centralized Configuration
Loads settings from .env file using pydantic-settings.
"""

from pydantic_settings import BaseSettings
from pydantic import Field
from functools import lru_cache


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    # --- API Keys ---
    gemini_api_key: str = Field(default="", description="Google Gemini API Key")
    kie_ai_api_key: str = Field(default="", description="KIE AI API Key")
    groq_api_key: str = Field(default="", description="Groq API Key")
    elevenlabs_api_key: str = Field(default="", description="ElevenLabs API Key")

    # --- AI Logic (single provider; no fallback — set via .env) ---
    ai_primary_provider: str = Field(
        default="gemini",
        description="AI provider: gemini, groq, or kie",
    )
    gemini_model_name: str = Field(
        default="gemini-2.0-flash",
        description="Gemini model id when AI_PRIMARY_PROVIDER=gemini",
    )
    groq_model_name: str = Field(
        default="llama-3.1-8b-instant",
        description="Groq model when AI_PRIMARY_PROVIDER=groq",
    )
    kie_model_name: str = Field(
        default="gemini-3.1-pro",
        description="KIE API model name when AI_PRIMARY_PROVIDER=kie",
    )
    kie_chat_url: str = Field(
        default="https://api.kie.ai/gemini-3.1-pro/v1/chat/completions",
        description="KIE chat completions URL (override if your endpoint differs)",
    )
    ai_max_output_tokens: int = Field(
        default=768,
        ge=64,
        le=8192,
        description="Max tokens per text chat reply",
    )
    ai_max_output_tokens_voice: int = Field(
        default=220,
        ge=32,
        le=1024,
        description="Max tokens for voice replies (keep TTS short and natural)",
    )
    ai_temperature: float = Field(
        default=0.7,
        ge=0.0,
        le=2.0,
        description="Sampling temperature",
    )
    groq_timeout_seconds: float = Field(
        default=45.0,
        description="HTTP timeout for Groq API calls",
    )
    kie_timeout_seconds: float = Field(
        default=60.0,
        description="HTTP timeout for KIE API calls",
    )

    # --- Language (text + voice replies; Whisper uses hi/en for STT) ---
    default_chat_language: str = Field(
        default="en",
        description="Default UI language when request omits language: en or hi",
    )

    # --- Conversation memory (injected into model; not full history) ---
    conversation_history_turns: int = Field(
        default=12,
        ge=1,
        le=40,
        description="Max prior user+assistant pairs to load from DB for this thread",
    )
    conversation_history_max_chars_per_message: int = Field(
        default=1800,
        ge=200,
        le=8000,
        description="Trim each stored user/assistant line so old long replies do not fill the context window",
    )

    # --- JWT ---
    jwt_secret_key: str = Field(
        default="serenova-dev-secret-key",
        description="Secret key for JWT encoding",
    )
    jwt_algorithm: str = "HS256"
    jwt_access_token_expire_minutes: int = 1440  # 24 hours

    # --- Database ---
    database_url: str = Field(
        default="sqlite+aiosqlite:///./serenova.db",
        description="Database connection string",
    )

    # --- Whisper ---
    whisper_model_size: str = Field(
        default="base",
        description="Whisper model size: tiny, base, small, medium, large",
    )

    # --- Server ---
    host: str = "0.0.0.0"
    port: int = 8000
    debug: bool = True

    # --- ElevenLabs Voice Presets ---
    # Map friendly names to ElevenLabs voice IDs
    # Default IDs are ElevenLabs pre-made voices; update with your own
    voice_presets: dict = {
        "female_default": {
            "voice_id": "EXAVITQu4vr4xnSDxMaL",   # Sarah
            "name": "Sarah — Warm & Soothing",
            "description": "A warm, soothing female voice perfect for meditation",
        },
        "female_calm": {
            "voice_id": "jBpfuIE2acCO8z3wKNLl",     # Gigi
            "name": "Gigi — Gentle & Calm",
            "description": "A gentle, calm female voice for relaxation",
        },
        "male_deep": {
            "voice_id": "onwK4e9ZLuTAKqWW03F9",     # Daniel
            "name": "Daniel — Deep & Reassuring",
            "description": "A deep, reassuring male voice for grounding exercises",
        },
        "male_soft": {
            "voice_id": "TX3LPaxmHKxFdv7VOQHJ",     # Liam
            "name": "Liam — Soft & Peaceful",
            "description": "A soft, peaceful male voice for sleep meditation",
        },
    }

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        extra = "ignore"


@lru_cache()
def get_settings() -> Settings:
    """Return cached settings instance."""
    return Settings()
