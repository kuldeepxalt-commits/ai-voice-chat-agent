"""
Serenova AI — Pydantic Models
Request/Response schemas for all API endpoints.
"""

from pydantic import BaseModel, EmailStr, Field, ConfigDict, field_validator
from typing import Optional, Literal, Any
import json

ChatLanguage = Literal["en", "hi"]
from datetime import datetime


# ──────────────────────────────────────────────────────────────
#  Digital wellbeing (optional; app sends what it tracks)
# ──────────────────────────────────────────────────────────────


class WellbeingSnapshot(BaseModel):
    """
    Optional snapshot from the user's wellbeing / digital-health layer.
    Known fields are validated; any extra keys from your app are kept (extra='allow').
    """

    model_config = ConfigDict(extra="allow")

    mood_1_to_5: Optional[int] = Field(
        None, ge=1, le=5, description="Self-reported mood 1–5"
    )
    stress_1_to_5: Optional[int] = Field(
        None, ge=1, le=5, description="Stress level 1–5"
    )
    sleep_quality_1_to_5: Optional[int] = Field(
        None, ge=1, le=5, description="Sleep quality last night 1–5"
    )
    sleep_hours_last_night: Optional[float] = Field(
        None, ge=0, le=24, description="Hours slept"
    )
    screen_time_minutes_today: Optional[int] = Field(
        None, ge=0, description="Screen time so far today"
    )
    movement_minutes_today: Optional[int] = Field(
        None, ge=0, description="Movement / activity minutes"
    )
    mindful_minutes_today: Optional[int] = Field(
        None, ge=0, description="Mindfulness or break minutes"
    )
    notifications_count_today: Optional[int] = Field(
        None, ge=0, description="Pings / pickups if tracked"
    )
    context_note: Optional[str] = Field(
        None,
        max_length=600,
        description="Free text from the app, e.g. 'long work day' or focus mode on",
    )

    @field_validator("context_note")
    @classmethod
    def strip_note(cls, v: str | None) -> str | None:
        if v is None:
            return None
        s = v.strip()
        return s or None


def wellbeing_snapshot_from_json(raw: str | None) -> Optional[WellbeingSnapshot]:
    """Parse optional JSON from multipart / query (voice)."""
    if not raw or not raw.strip():
        return None
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        raise ValueError("wellbeing_json must be valid JSON") from None
    if not isinstance(data, dict):
        raise ValueError("wellbeing_json must be a JSON object")
    return WellbeingSnapshot.model_validate(data)


def wellbeing_to_prompt_dict(snap: WellbeingSnapshot | None) -> dict[str, Any] | None:
    if snap is None:
        return None
    d = snap.model_dump(exclude_none=True)
    return d if d else None


# ──────────────────────────────────────────────────────────────
#  Authentication Models
# ──────────────────────────────────────────────────────────────

class UserCreate(BaseModel):
    """Registration request."""
    email: EmailStr
    name: str = Field(..., min_length=2, max_length=100)
    password: str = Field(..., min_length=6, max_length=128)


class UserLogin(BaseModel):
    """Login request."""
    email: EmailStr
    password: str


class UserResponse(BaseModel):
    """User info response."""
    id: int
    email: str
    name: str
    created_at: datetime

    class Config:
        from_attributes = True


class Token(BaseModel):
    """JWT token response."""
    access_token: str
    token_type: str = "bearer"
    user: UserResponse


class TokenData(BaseModel):
    """Decoded token payload."""
    user_id: Optional[int] = None
    email: Optional[str] = None


# ──────────────────────────────────────────────────────────────
#  Chat Models
# ──────────────────────────────────────────────────────────────

class ChatRequest(BaseModel):
    """Text chat request (channel=text; same conversation_id can exist for voice with separate memory)."""
    message: str = Field(
        ...,
        min_length=1,
        max_length=2000,
        description="User's message to the AI coach",
    )
    conversation_id: Optional[str] = Field(
        None,
        description="Text-thread id only; voice history is stored under channel=voice",
    )
    language: Optional[ChatLanguage] = Field(
        None,
        description="en = English replies, hi = Hindi replies (default from server DEFAULT_CHAT_LANGUAGE)",
    )
    wellbeing: Optional[WellbeingSnapshot] = Field(
        None,
        description="Digital wellbeing snapshot; coach personalizes replies without listing raw stats",
    )

    @field_validator("wellbeing", mode="before")
    @classmethod
    def cap_wellbeing_size(cls, v: Any) -> Any:
        if v is None or isinstance(v, WellbeingSnapshot):
            return v
        if isinstance(v, dict):
            if len(json.dumps(v, ensure_ascii=False)) > 6000:
                raise ValueError("wellbeing payload too large (max ~6KB JSON)")
            return v
        return v


class ChatResponse(BaseModel):
    """Text chat response."""
    response: str
    conversation_id: str


# ──────────────────────────────────────────────────────────────
#  Voice Models
# ──────────────────────────────────────────────────────────────

class VoiceResponseRequest(BaseModel):
    """Voice response request (text → speech)."""
    text: str = Field(..., min_length=1, max_length=5000)
    voice: str = Field(
        default="female_default",
        description="Voice preset: female_default, female_calm, male_deep, male_soft",
    )


class VoicePreset(BaseModel):
    """Voice preset info."""
    preset_id: str
    voice_id: str
    name: str
    description: str


class VoiceListResponse(BaseModel):
    """Available voices response."""
    voices: list[VoicePreset]


# ──────────────────────────────────────────────────────────────
#  Meditation Models
# ──────────────────────────────────────────────────────────────

class MeditationRequest(BaseModel):
    """Guided meditation request."""
    duration: int = Field(
        default=5,
        ge=1,
        le=30,
        description="Meditation duration in minutes (1–30)",
    )
    focus: Literal[
        "stress_relief",
        "anxiety_calming",
        "sleep",
        "focus",
        "self_compassion",
        "morning",
    ] = Field(
        default="stress_relief",
        description="Focus area for the meditation",
    )
    voice: Optional[str] = Field(
        default=None,
        description="Optional voice preset for audio version",
    )


class MeditationResponse(BaseModel):
    """Guided meditation response."""
    meditation_text: str
    duration: int
    focus: str
    has_audio: bool = False
    audio_url: Optional[str] = None


# ──────────────────────────────────────────────────────────────
#  Health Check
# ──────────────────────────────────────────────────────────────

class HealthResponse(BaseModel):
    """Health check response."""
    status: str = "healthy"
    version: str = "1.0.0"
    service: str = "Serenova AI Calm Assistant"
