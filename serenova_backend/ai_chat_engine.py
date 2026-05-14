"""
Serenova AI — AI Chat Engine
Single provider per AI_PRIMARY_PROVIDER in .env (gemini, groq, kie).
No cross-provider fallback — faster, predictable latency.
"""

import asyncio
import json
import logging
import re
import uuid
from typing import Any

import google.generativeai as genai
import requests
from groq import Groq
from sqlalchemy import select

from config import get_settings
from database import Conversation, async_session
from prompts import (
    BREATHING_EXERCISE_PROMPT,
    CALM_ASSISTANT_TEXT_PROMPT,
    CALM_ASSISTANT_VOICE_PROMPT,
    LANGUAGE_RULE_HINDI,
    MEDITATION_GENERATOR_PROMPT,
)

logger = logging.getLogger(__name__)
settings = get_settings()

genai.configure(api_key=settings.gemini_api_key)

_groq_client: Groq | None = None
if settings.groq_api_key and "YOUR_GROQ_API_KEY" not in settings.groq_api_key:
    _groq_client = Groq(api_key=settings.groq_api_key)


def _max_tokens_for_mode(mode: str) -> int:
    if mode == "voice":
        return settings.ai_max_output_tokens_voice
    return settings.ai_max_output_tokens


def _generation_config(mode: str = "text"):
    return genai.GenerationConfig(
        temperature=settings.ai_temperature,
        top_p=0.9,
        max_output_tokens=_max_tokens_for_mode(mode),
    )


def _gemini_model(mode: str = "text"):
    return genai.GenerativeModel(
        model_name=settings.gemini_model_name,
        generation_config=_generation_config(mode),
    )


def _messages_to_openai(messages: list[dict]) -> list[dict]:
    out = []
    for m in messages:
        role = m["role"]
        if role == "model":
            role = "assistant"
        content = m["parts"][0] if isinstance(m.get("parts"), list) else m.get("content", "")
        out.append({"role": role, "content": content})
    return out


def _call_groq_sync(messages: list[dict], max_tokens: int) -> str:
    if not _groq_client:
        raise RuntimeError("GROQ_API_KEY not configured")
    openai_msgs = _messages_to_openai(messages)
    completion = _groq_client.chat.completions.create(
        model=settings.groq_model_name,
        messages=openai_msgs,
        temperature=settings.ai_temperature,
        max_tokens=max_tokens,
        top_p=1,
        stream=False,
        timeout=settings.groq_timeout_seconds,
    )
    return completion.choices[0].message.content or ""


def _call_kie_sync(messages: list[dict], max_tokens: int) -> str:
    if not settings.kie_ai_api_key or "YOUR_KIE_AI_API_KEY" in settings.kie_ai_api_key:
        raise RuntimeError("KIE_AI_API_KEY not configured")
    openai_msgs = _messages_to_openai(messages)
    payload = {
        "model": settings.kie_model_name,
        "messages": openai_msgs,
        "stream": False,
        "max_tokens": max_tokens,
    }
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {settings.kie_ai_api_key}",
    }
    response = requests.post(
        settings.kie_chat_url,
        headers=headers,
        json=payload,
        timeout=settings.kie_timeout_seconds,
    )
    response.raise_for_status()
    data = response.json()
    if "choices" not in data:
        raise RuntimeError(f"KIE unexpected response: {data}")
    return data["choices"][0]["message"]["content"] or ""


def _complete_sync(
    provider: str,
    messages: list[dict],
    user_message: str,
    mode: str = "text",
) -> str:
    """Blocking completion for the configured provider (run in thread pool)."""
    p = provider.lower()
    max_tok = _max_tokens_for_mode(mode)
    if p == "groq":
        return _call_groq_sync(messages, max_tok)
    if p == "kie":
        return _call_kie_sync(messages, max_tok)
    if p == "gemini":
        model = _gemini_model(mode)
        history = messages[:-1]
        chat = model.start_chat(history=history)
        resp = chat.send_message(user_message)
        return resp.text or ""
    raise ValueError(f"Unknown AI_PRIMARY_PROVIDER: {provider}. Use gemini, groq, or kie.")


def _trim_for_context(text: str) -> str:
    """Keep recent history useful without stuffing the model with huge old replies."""
    max_c = settings.conversation_history_max_chars_per_message
    if len(text) <= max_c:
        return text
    return text[: max_c - 24].rstrip() + "\n… (earlier text trimmed)"


async def _get_history_from_db(
    conversation_id: str,
    channel: str,
    user_id: int | None,
):
    """
    Load the most recent N user+assistant turns for this thread (text vs voice, per user).
    N comes from CONVERSATION_HISTORY_TURNS in .env — not the full DB history.
    """
    if not conversation_id:
        return []
    limit = settings.conversation_history_turns
    async with async_session() as session:
        stmt = (
            select(Conversation)
            .where(
                Conversation.conversation_id == conversation_id,
                Conversation.channel == channel,
            )
            .order_by(Conversation.timestamp.desc())
            .limit(limit)
        )
        if user_id is not None:
            stmt = stmt.where(Conversation.user_id == user_id)
        else:
            stmt = stmt.where(Conversation.user_id.is_(None))
        result = await session.execute(stmt)
        conversations = result.scalars().all()
        rows = list(reversed(conversations))
        if rows:
            logger.debug(
                "Conversation memory: loading %d prior turn(s) for conv=%s channel=%s",
                len(rows),
                conversation_id[:12] + "…" if len(conversation_id) > 12 else conversation_id,
                channel,
            )
        return [
            {
                "user": _trim_for_context(c.message),
                "assistant": _trim_for_context(c.ai_response),
            }
            for c in rows
        ]


def _resolve_language(language: str | None) -> str:
    lang = (language or settings.default_chat_language or "en").lower()
    return lang if lang in ("en", "hi") else "en"


def _format_wellbeing_block(wellbeing: dict[str, Any] | None) -> str:
    """Turn app wellbeing dict into a short context block for the system prompt."""
    if not wellbeing:
        return ""
    lines: list[str] = []
    for k in sorted(wellbeing.keys(), key=lambda x: str(x)):
        v = wellbeing[k]
        if v is None or v == "":
            continue
        label = str(k).replace("_", " ")
        if isinstance(v, (dict, list)):
            v = json.dumps(v, ensure_ascii=False)[:500]
        lines.append(f"• {label}: {v}")
    if not lines:
        return ""
    return (
        "\n\n--- Context from the user's wellbeing / digital-health data today "
        "(use to personalize like a real coach; never dump as a cold list) ---\n"
        + "\n".join(lines)
    )


def _build_messages_for_model(
    user_message: str,
    conversation_id: str,
    mode: str,
    history: list,
    language: str,
    wellbeing: dict[str, Any] | None = None,
):
    system_prompt = CALM_ASSISTANT_VOICE_PROMPT if mode == "voice" else CALM_ASSISTANT_TEXT_PROMPT
    system_prompt = system_prompt + _format_wellbeing_block(wellbeing)
    if language == "hi":
        system_prompt = system_prompt + LANGUAGE_RULE_HINDI
    opener = (
        "मैं सेरेनोवा हूँ। आप कैसा महसूस कर रहे हैं?"
        if language == "hi"
        else "I understand. I'm Serenova... How are you feeling?"
    )
    messages_for_model = [
        {"role": "user", "parts": [system_prompt]},
        {"role": "model", "parts": [opener]},
    ]
    # Prior turns (same user + conversation_id + channel), bounded by settings
    for entry in history:
        messages_for_model.append({"role": "user", "parts": [entry["user"]]})
        messages_for_model.append({"role": "model", "parts": [entry["assistant"]]})
    messages_for_model.append({"role": "user", "parts": [user_message]})
    return messages_for_model


async def generate_response_stream(
    user_message: str,
    conversation_id: str | None = None,
    mode: str = "text",
    user_id: int | None = None,
    language: str | None = None,
    wellbeing: dict[str, Any] | None = None,
):
    if conversation_id is None:
        conversation_id = str(uuid.uuid4())

    lang = _resolve_language(language)
    history = await _get_history_from_db(conversation_id, channel=mode, user_id=user_id)
    messages_for_model = _build_messages_for_model(
        user_message,
        conversation_id,
        mode,
        history,
        language=lang,
        wellbeing=wellbeing,
    )
    provider = settings.ai_primary_provider.lower()

    if provider == "gemini":
        model = _gemini_model(mode)
        chat = model.start_chat(history=messages_for_model[:-1])
        response = await chat.send_message_async(user_message, stream=True)
        sentence_buffer = ""
        async for chunk in response:
            text = getattr(chunk, "text", None) or ""
            if not text:
                continue
            sentence_buffer += text
            if any(p in sentence_buffer for p in [". ", "! ", "? ", "\n"]):
                yield sentence_buffer.strip(), conversation_id
                sentence_buffer = ""
        if sentence_buffer.strip():
            yield sentence_buffer.strip(), conversation_id
        return

    full_text = await asyncio.to_thread(
        _complete_sync, provider, messages_for_model, user_message, mode
    )
    sentences = re.split(r"(?<=[.!?])\s+", full_text)
    for sentence in sentences:
        if sentence.strip():
            yield sentence.strip(), conversation_id


async def generate_response(
    user_message: str,
    conversation_id: str | None = None,
    mode: str = "text",
    user_id: int | None = None,
    language: str | None = None,
    wellbeing: dict[str, Any] | None = None,
) -> tuple[str, str]:
    """mode must be 'text' or 'voice' — controls prompt and DB channel (separate histories)."""
    full_text = ""
    conv_id = conversation_id
    async for chunk, cid in generate_response_stream(
        user_message,
        conversation_id,
        mode=mode,
        user_id=user_id,
        language=language,
        wellbeing=wellbeing,
    ):
        full_text += chunk + " "
        conv_id = cid

    async with async_session() as session:
        conv = Conversation(
            conversation_id=conv_id,
            channel=mode,
            user_id=user_id,
            message=user_message,
            ai_response=full_text.strip(),
        )
        session.add(conv)
        await session.commit()

    return full_text.strip(), conv_id


async def generate_meditation(duration: int = 5, focus: str = "stress_relief") -> str:
    prompt = f"""{MEDITATION_GENERATOR_PROMPT}

Please create a {duration}-minute guided meditation session focused on: {focus}

The meditation should:
• Be appropriate for {duration} minutes when read aloud at a calm pace
• Focus specifically on {focus.replace('_', ' ')}
• Include natural pauses marked with "..."
• Be structured with a clear beginning, middle, and gentle ending
"""
    messages = [{"role": "user", "parts": [prompt]}]
    provider = settings.ai_primary_provider.lower()
    if provider == "gemini":
        return await asyncio.to_thread(
            lambda: (_gemini_model("text").generate_content(prompt).text or "")
        )
    return await asyncio.to_thread(_complete_sync, provider, messages, prompt, "text")


async def generate_breathing_exercise(technique: str = "box_breathing") -> str:
    prompt = f"""{BREATHING_EXERCISE_PROMPT}

Please guide the user through the "{technique}" breathing exercise.
Make it feel personal and calming.
"""
    messages = [{"role": "user", "parts": [prompt]}]
    provider = settings.ai_primary_provider.lower()
    if provider == "gemini":
        return await asyncio.to_thread(
            lambda: (_gemini_model("text").generate_content(prompt).text or "")
        )
    return await asyncio.to_thread(_complete_sync, provider, messages, prompt, "text")
