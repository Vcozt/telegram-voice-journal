"""Memory writer — formats structured journal entry and appends to daily memory file."""

from datetime import datetime, timezone, timedelta
from pathlib import Path

from . import config

# WIB (owner's timezone)
TZ_WIB = timezone(timedelta(hours=7))


def write_entry(entry: dict, audio_info: dict | None = None) -> str:
    """Write structured journal entry to daily memory file.

    Returns the file path that was written to.
    """
    now = datetime.now(TZ_WIB)
    date_str = now.strftime("%Y-%m-%d")
    time_str = now.strftime("%H:%M")
    filename = config.MEMORY_FILENAME_FORMAT.format(date=date_str)
    filepath = Path(config.MEMORY_DIR) / filename

    # Ensure directory exists
    filepath.parent.mkdir(parents=True, exist_ok=True)

    # Build markdown section
    md = _format_entry(entry, time_str, audio_info)

    # Append to file (or create)
    with open(filepath, "a", encoding="utf-8") as f:
        f.write(md)

    return str(filepath)


def _format_entry(entry: dict, time_str: str, audio_info: dict | None = None) -> str:
    """Format structured entry into markdown."""
    lines = []

    # Header
    title = entry.get("title", "Voice Note")
    lines.append(f"\n## 🎙️ {title}")
    lines.append(f"*Voice journal — {time_str} WIB*")
    lines.append("")

    # Summary
    summary = entry.get("summary", "")
    if summary:
        lines.append(f"> {summary}")
        lines.append("")

    # Sections
    for section in entry.get("sections", []):
        heading = section.get("heading", "")
        content = section.get("content", "")
        if heading:
            lines.append(f"### {heading}")
        if content:
            lines.append(content)
        lines.append("")

    # Action items
    actions = entry.get("action_items", [])
    if actions:
        lines.append("**Action items:**")
        for item in actions:
            lines.append(f"- [ ] {item}")
        lines.append("")

    # Decisions
    decisions = entry.get("decisions", [])
    if decisions:
        lines.append("**Decisions:**")
        for d in decisions:
            lines.append(f"- {d}")
        lines.append("")

    # Tags
    tags = entry.get("tags", [])
    if tags:
        lines.append(f"*Tags: {', '.join(tags)}*")
        lines.append("")

    # Audio metadata
    if audio_info:
        duration = audio_info.get("duration", 0)
        lang = audio_info.get("language", "?")
        lines.append(f"*Audio: {duration:.1f}s, lang={lang}*")
        lines.append("")

    lines.append("---")
    lines.append("")

    return "\n".join(lines)
