"""Telegram webhook — handles voice messages from Telegram Bot API."""

import logging
from pathlib import Path

import httpx

from . import config
from .whisper import transcribe_file
from .llm import structure_transcription
from .memory_writer import write_entry

logger = logging.getLogger("tvj.webhook")

# Download directory for voice files
DOWNLOAD_DIR = Path(config.MEMORY_DIR).parent / "tvj-downloads"


def handle_update(update: dict) -> dict:
    """Process a Telegram update. Returns {"status": "ok"} or error."""
    message = update.get("message", {})

    # Security: check allowed users
    if config.TELEGRAM_ALLOWED_USERS:
        allowed = [int(uid.strip()) for uid in config.TELEGRAM_ALLOWED_USERS.split(",") if uid.strip()]
        user_id = message.get("from", {}).get("id")
        if allowed and user_id not in allowed:
            logger.warning(f"Unauthorized user: {user_id}")
            return {"status": "ignored", "reason": "unauthorized"}

    # Check if it's a voice message
    voice = message.get("voice")
    if not voice:
        return {"status": "ignored", "reason": "not_voice"}

    chat_id = message.get("chat", {}).get("id")
    message_id = message.get("message_id")
    voice_file_id = voice.get("file_id")
    duration = voice.get("duration", 0)

    logger.info(f"Voice message: chat={chat_id}, duration={duration}s")

    try:
        # 1. Download voice file from Telegram
        audio_path = _download_voice(voice_file_id)
        logger.info(f"Downloaded to: {audio_path}")

        # 2. Transcribe via Whisper
        transcription = transcribe_file(str(audio_path))
        text = transcription.get("text", "")
        logger.info(f"Transcribed ({len(text)} chars): {text[:100]}...")

        if not text.strip():
            _send_reply(chat_id, "⚠️ Transcription kosong. Coba record lebih lama.")
            return {"status": "error", "reason": "empty_transcription"}

        # 3. Structure via LLM
        structured = structure_transcription(text)
        logger.info(f"Structured: title={structured.get('title', '?')}")

        # 4. Write to memory file
        filepath = write_entry(structured, transcription)
        logger.info(f"Written to: {filepath}")

        # 5. Send confirmation
        title = structured.get("title", "Voice Note")
        actions = structured.get("action_items", [])
        decisions = structured.get("decisions", [])

        reply_parts = [f"✅ *Journal entry saved!*"]
        reply_parts.append(f"📝 {title}")
        if actions:
            reply_parts.append(f"📋 {len(actions)} action item(s)")
        if decisions:
            reply_parts.append(f"🎯 {len(decisions)} decision(s)")
        reply_parts.append(f"📁 `{filepath}`")

        _send_reply(chat_id, "\n".join(reply_parts))

        # Cleanup
        audio_path.unlink(missing_ok=True)

        return {"status": "ok", "filepath": filepath}

    except Exception as e:
        logger.exception(f"Error processing voice: {e}")
        _send_reply(chat_id, f"❌ Error: {e!s}")
        return {"status": "error", "reason": str(e)}


def _download_voice(file_id: str) -> Path:
    """Download a voice file from Telegram."""
    DOWNLOAD_DIR.mkdir(parents=True, exist_ok=True)

    url = f"https://api.telegram.org/bot{config.TELEGRAM_BOT_TOKEN}/getFile"
    resp = httpx.get(url, params={"file_id": file_id}, timeout=30)
    resp.raise_for_status()

    file_path = resp.json()["result"]["file_path"]
    download_url = f"https://api.telegram.org/file/bot{config.TELEGRAM_BOT_TOKEN}/{file_path}"

    local_path = DOWNLOAD_DIR / f"{file_id}.ogg"
    with httpx.stream("GET", download_url, timeout=60) as r:
        r.raise_for_status()
        with open(local_path, "wb") as f:
            for chunk in r.iter_bytes():
                f.write(chunk)

    return local_path


def _send_reply(chat_id: int, text: str) -> None:
    """Send a text reply to Telegram."""
    url = f"https://api.telegram.org/bot{config.TELEGRAM_BOT_TOKEN}/sendMessage"
    httpx.post(
        url,
        json={
            "chat_id": chat_id,
            "text": text,
            "parse_mode": "Markdown",
        },
        timeout=15,
    )
