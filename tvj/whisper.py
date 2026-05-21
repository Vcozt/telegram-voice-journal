"""Whisper transcription — supports OpenAI API and local whisper.cpp."""

import subprocess
import tempfile
from pathlib import Path

import httpx

from . import config


def transcribe_file(audio_path: str, language: str | None = None) -> dict:
    """Transcribe an audio file. Returns {"text": str, "language": str, "duration": float}."""
    lang = language or config.WHISPER_LANGUAGE

    if config.WHISPER_PROVIDER == "local":
        return _transcribe_local(audio_path, lang)
    else:
        return _transcribe_openai(audio_path, lang)


def _transcribe_openai(audio_path: str, language: str) -> dict:
    """Transcribe via OpenAI-compatible Whisper API."""
    url = f"{config.WHISPER_API_BASE.rstrip('/')}/audio/transcriptions"

    headers = {}
    if config.WHISPER_API_KEY:
        headers["Authorization"] = f"Bearer {config.WHISPER_API_KEY}"

    with open(audio_path, "rb") as f:
        files = {"file": (Path(audio_path).name, f, "audio/ogg")}
        data = {
            "model": config.WHISPER_MODEL,
            "language": language,
            "response_format": "verbose_json",
        }
        resp = httpx.post(url, files=files, data=data, headers=headers, timeout=120)
        resp.raise_for_status()

    result = resp.json()
    return {
        "text": result.get("text", ""),
        "language": result.get("language", language),
        "duration": result.get("duration", 0),
    }


def _transcribe_local(audio_path: str, language: str) -> dict:
    """Transcribe via local whisper.cpp CLI."""
    # Convert OGG to WAV first (whisper.cpp needs WAV)
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
        wav_path = tmp.name

    try:
        subprocess.run(
            ["ffmpeg", "-i", audio_path, "-ar", "16000", "-ac", "1", "-y", wav_path],
            check=True,
            capture_output=True,
        )

        result = subprocess.run(
            [
                "whisper-cli",
                "-m", str(Path(config.WHISPER_MODEL).resolve()),
                "-l", language,
                "--output-format", "json",
                wav_path,
            ],
            capture_output=True,
            text=True,
            check=True,
        )

        import json
        # whisper-cli outputs to stdout or file
        output = json.loads(result.stdout) if result.stdout.strip() else {"text": ""}
        return {
            "text": output.get("text", ""),
            "language": language,
            "duration": output.get("duration", 0),
        }
    finally:
        Path(wav_path).unlink(missing_ok=True)
