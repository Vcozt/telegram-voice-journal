"""LLM structuring — turns raw transcription into structured journal entry."""

import json

import httpx

from . import config

STRUCTURE_PROMPT = """You are a journal structuring assistant. Given a raw voice transcription, produce a structured journal entry in markdown.

Rules:
1. Keep the original language (don't translate).
2. Extract: topic/title, key points, action items, decisions made.
3. If the speaker mentions specific names, dates, numbers — preserve them exactly.
4. If there's no clear structure (just rambling), summarize the main idea.
5. Output ONLY valid JSON, no markdown code fences.

Output schema:
{
  "title": "short title for this entry",
  "summary": "2-3 sentence summary",
  "sections": [
    {
      "heading": "Section heading",
      "content": "Section content"
    }
  ],
  "action_items": ["item 1", "item 2"],
  "decisions": ["decision 1"],
  "tags": ["tag1", "tag2"]
}

Transcription:
---
{transcription}
---

Structured JSON:"""


def structure_transcription(text: str) -> dict:
    """Send transcription to LLM and get structured journal entry."""
    prompt = STRUCTURE_PROMPT.format(transcription=text)

    headers = {"Content-Type": "application/json"}
    if config.LLM_API_KEY:
        headers["Authorization"] = f"Bearer {config.LLM_API_KEY}"

    payload = {
        "model": config.LLM_MODEL,
        "messages": [{"role": "user", "content": prompt}],
        "max_tokens": config.LLM_MAX_TOKENS,
        "temperature": config.LLM_TEMPERATURE,
        "stream": False,
    }

    resp = httpx.post(
        f"{config.LLM_BASE_URL.rstrip('/')}/chat/completions",
        json=payload,
        headers=headers,
        timeout=60,
    )
    resp.raise_for_status()

    # Handle SSE or JSON response
    content_type = resp.headers.get("content-type", "")
    if "text/event-stream" in content_type:
        raw = _parse_sse(resp.text)
    else:
        raw = resp.json()["choices"][0]["message"]["content"]

    # Extract JSON from response (may have markdown fences)
    raw = raw.strip()
    if raw.startswith("```"):
        raw = raw.split("\n", 1)[1]
        if raw.endswith("```"):
            raw = raw[:-3]
        raw = raw.strip()

    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        # Fallback: return raw text as single section
        return {
            "title": "Voice Note",
            "summary": text[:200],
            "sections": [{"heading": "Notes", "content": text}],
            "action_items": [],
            "decisions": [],
            "tags": [],
        }


def _parse_sse(text: str) -> str:
    """Parse SSE response from OpenAI-compatible API."""
    content = ""
    for line in text.strip().split("\n"):
        if line.startswith("data: "):
            data = line[6:]
            if data.strip() == "[DONE]":
                break
            try:
                chunk = json.loads(data)
                delta = chunk.get("choices", [{}])[0].get("delta", {})
                content += delta.get("content", "")
            except (json.JSONDecodeError, IndexError, KeyError):
                continue
    return content
