"""Tests for telegram-voice-journal core logic."""

import json
import os
import tempfile
from pathlib import Path
from unittest.mock import patch, MagicMock

import pytest


# ── Config ──

def test_config_loads():
    """Config module should load without crashing."""
    os.environ["TELEGRAM_BOT_TOKEN"] = "test-token"
    from tvj import config
    assert config.TELEGRAM_BOT_TOKEN == "test-token"
    assert config.PORT == 8089


# ── Memory Writer ──

def test_format_entry():
    """Entry formatting produces valid markdown."""
    from tvj.memory_writer import _format_entry

    entry = {
        "title": "Sprint Planning",
        "summary": "Discussed Q3 priorities.",
        "sections": [
            {"heading": "Topics", "content": "Discussed API refactoring and docs update."},
        ],
        "action_items": ["Refactor auth module", "Update API docs"],
        "decisions": ["Use REST for v2"],
        "tags": ["sprint", "planning"],
    }

    result = _format_entry(entry, "14:30", {"duration": 45.2, "language": "id"})

    assert "## 🎙️ Sprint Planning" in result
    assert "Discussed Q3 priorities." in result
    assert "- [ ] Refactor auth module" in result
    assert "- [ ] Update API docs" in result
    assert "- Use REST for v2" in result
    assert "Tags: sprint, planning" in result
    assert "45.2s" in result


def test_format_entry_minimal():
    """Minimal entry should not crash."""
    from tvj.memory_writer import _format_entry

    entry = {"title": "Quick Note", "summary": "Just testing.", "sections": [], "action_items": [], "decisions": [], "tags": []}
    result = _format_entry(entry, "09:00", None)

    assert "Quick Note" in result
    assert "Just testing." in result


# ── LLM SSE Parsing ──

def test_parse_sse():
    """SSE parser handles normal chunks."""
    from tvj.llm import _parse_sse

    sse = (
        'data: {"choices":[{"delta":{"content":"Hello"}}]}\n'
        'data: {"choices":[{"delta":{"content":" world"}}]}\n'
        'data: [DONE]\n'
    )
    result = _parse_sse(sse)
    assert result == "Hello world"


def test_parse_sse_empty():
    """SSE parser handles empty input."""
    from tvj.llm import _parse_sse
    assert _parse_sse("") == ""


def test_parse_sse_malformed():
    """SSE parser skips malformed lines."""
    from tvj.llm import _parse_sse

    sse = (
        'data: not json\n'
        'data: {"choices":[{"delta":{"content":"ok"}}]}\n'
        'random line\n'
    )
    result = _parse_sse(sse)
    assert result == "ok"


# ── Webhook Security ──

def test_unauthorized_user():
    """Webhook rejects unauthorized users."""
    os.environ["TELEGRAM_BOT_TOKEN"] = "test-token"
    os.environ["TELEGRAM_ALLOWED_USERS"] = "12345"

    from tvj import config
    config.TELEGRAM_ALLOWED_USERS = "12345"

    from tvj.webhook import handle_update

    update = {
        "message": {
            "from": {"id": 99999},
            "chat": {"id": 100},
            "message_id": 1,
            "voice": {"file_id": "abc", "duration": 5},
        }
    }
    result = handle_update(update)
    assert result["status"] == "ignored"
    assert result["reason"] == "unauthorized"


def test_non_voice_ignored():
    """Non-voice messages are ignored."""
    os.environ["TELEGRAM_BOT_TOKEN"] = "test-token"
    os.environ.pop("TELEGRAM_ALLOWED_USERS", None)

    from tvj import config
    config.TELEGRAM_ALLOWED_USERS = ""

    from tvj.webhook import handle_update
    update = {"message": {"chat": {"id": 100}, "text": "hello"}}
    result = handle_update(update)
    assert result["status"] == "ignored"
    assert result["reason"] == "not_voice"
