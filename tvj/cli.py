"""CLI — main entry point for telegram-voice-journal."""

import json
import logging
import sys
from pathlib import Path

import click

from . import __version__


@click.group()
@click.version_option(__version__, prog_name="tvj")
@click.option("-v", "--verbose", is_flag=True, help="Enable verbose logging")
def main(verbose: bool):
    """telegram-voice-journal — Voice-to-journal pipeline."""
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s [%(name)s] %(levelname)s: %(message)s",
        datefmt="%H:%M:%S",
    )


@main.command()
@click.option("--host", default=None, help="Bind host (default: from config)")
@click.option("--port", default=None, type=int, help="Bind port (default: from config)")
def serve(host: str | None, port: int | None):
    """Start the webhook server to receive Telegram voice messages."""
    from . import config
    if host:
        config.HOST = host
    if port:
        config.PORT = port
    from .server import run_server
    run_server()


@main.command()
@click.argument("audio_path")
@click.option("--language", "-l", default=None, help="Override language code")
def transcribe(audio_path: str, language: str | None):
    """Transcribe a local audio file (debug/test command)."""
    from .whisper import transcribe_file
    result = transcribe_file(audio_path, language)
    click.echo(json.dumps(result, indent=2, ensure_ascii=False))


@main.command()
@click.argument("text")
def structure(text: str):
    """Structure raw text into journal entry (debug/test command)."""
    from .llm import structure_transcription
    result = structure_transcription(text)
    click.echo(json.dumps(result, indent=2, ensure_ascii=False))


@main.command()
@click.argument("audio_path")
@click.option("--language", "-l", default=None, help="Override language code")
def process(audio_path: str, language: str | None):
    """Full pipeline: transcribe → structure → write to memory (test command)."""
    from .whisper import transcribe_file
    from .llm import structure_transcription
    from .memory_writer import write_entry

    click.echo("🎤 Transcribing...")
    transcription = transcribe_file(audio_path, language)
    text = transcription.get("text", "")
    click.echo(f"   Result: {text[:100]}...")

    click.echo("🧠 Structuring...")
    structured = structure_transcription(text)
    click.echo(f"   Title: {structured.get('title', '?')}")

    click.echo("📝 Writing to memory...")
    filepath = write_entry(structured, transcription)
    click.echo(f"   Saved to: {filepath}")

    click.echo("✅ Done!")


@main.command()
def config_check():
    """Show effective configuration (redacted)."""
    from . import config
    secrets = {"TELEGRAM_BOT_TOKEN", "WHISPER_API_KEY", "LLM_API_KEY", "TELEGRAM_WEBHOOK_SECRET"}
    fields = [
        ("TELEGRAM_BOT_TOKEN", config.TELEGRAM_BOT_TOKEN),
        ("TELEGRAM_ALLOWED_USERS", config.TELEGRAM_ALLOWED_USERS),
        ("WHISPER_PROVIDER", config.WHISPER_PROVIDER),
        ("WHISPER_API_BASE", config.WHISPER_API_BASE),
        ("WHISPER_MODEL", config.WHISPER_MODEL),
        ("WHISPER_LANGUAGE", config.WHISPER_LANGUAGE),
        ("LLM_BASE_URL", config.LLM_BASE_URL),
        ("LLM_MODEL", config.LLM_MODEL),
        ("MEMORY_DIR", config.MEMORY_DIR),
        ("HOST", config.HOST),
        ("PORT", config.PORT),
    ]
    for name, val in fields:
        if name in secrets and val:
            display = val[:4] + "…" + val[-4:] if len(val) > 12 else "•••"
        else:
            display = val or "(not set)"
        click.echo(f"  {name:30s} = {display}")


if __name__ == "__main__":
    main()
