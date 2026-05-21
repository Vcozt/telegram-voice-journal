"""Configuration — reads from env vars and .env file."""

import os
from pathlib import Path
from dotenv import load_dotenv

# Load .env from project root or ~/.agent/credentials/tvj.env
_env_paths = [
    Path.cwd() / ".env",
    Path.home() / ".agent" / "credentials" / "tvj.env",
]
for p in _env_paths:
    if p.exists():
        load_dotenv(p)
        break


def _env(key: str, default: str | None = None, required: bool = False) -> str:
    val = os.environ.get(key, default)
    if required and not val:
        raise RuntimeError(f"Missing required env var: {key}")
    return val or ""


# Telegram
TELEGRAM_BOT_TOKEN = _env("TELEGRAM_BOT_TOKEN", required=True)
TELEGRAM_WEBHOOK_SECRET = _env("TELEGRAM_WEBHOOK_SECRET", "")
TELEGRAM_ALLOWED_USERS = _env("TELEGRAM_ALLOWED_USERS", "")  # comma-separated user IDs

# Whisper
WHISPER_PROVIDER = _env("WHISPER_PROVIDER", "openai")  # "openai" or "local"
WHISPER_API_KEY = _env("WHISPER_API_KEY", "")
WHISPER_API_BASE = _env("WHISPER_API_BASE", "https://api.openai.com/v1")
WHISPER_MODEL = _env("WHISPER_MODEL", "whisper-1")
WHISPER_LANGUAGE = _env("WHISPER_LANGUAGE", "id")  # default Indonesian

# LLM (for structuring)
LLM_API_KEY = _env("LLM_API_KEY", "")
LLM_BASE_URL = _env("LLM_BASE_URL", "http://127.0.0.1:20128/v1")
LLM_MODEL = _env("LLM_MODEL", "Kiro")
LLM_MAX_TOKENS = int(_env("LLM_MAX_TOKENS", "1024"))
LLM_TEMPERATURE = float(_env("LLM_TEMPERATURE", "0.3"))

# Memory output
MEMORY_DIR = _env("MEMORY_DIR", str(Path.home() / ".openclaw" / "workspace" / "memory"))
MEMORY_FILENAME_FORMAT = _env("MEMORY_FILENAME_FORMAT", "{date}.md")  # {date} = YYYY-MM-DD

# Server
HOST = _env("HOST", "0.0.0.0")
PORT = int(_env("PORT", "8089"))
