"""Thin wrapper over the Claude API used for tailoring, cover letters and email triage."""
from __future__ import annotations

import os

MODEL = os.environ.get("JOBHUNT_MODEL", "claude-sonnet-5-5")


def ask(system: str, prompt: str, max_tokens: int = 4000) -> str:
    try:
        import anthropic
    except ImportError as e:  # pragma: no cover
        raise RuntimeError("pip install anthropic, and set ANTHROPIC_API_KEY") from e
    client = anthropic.Anthropic()
    msg = client.messages.create(
        model=MODEL, max_tokens=max_tokens, system=system,
        messages=[{"role": "user", "content": prompt}],
    )
    return "".join(b.text for b in msg.content if getattr(b, "type", "") == "text").strip()
