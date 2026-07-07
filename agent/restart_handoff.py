"""Restart-handoff helpers for splitting heavy Hermes sessions.

A restart handoff is a small working artifact, not a curated knowledge note. It
captures just enough state to continue a task in a fresh session without
replaying broad searches, large logs, or stale debugging context.
"""

from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path
from typing import Any, Iterable

DEFAULT_LARGE_OUTPUT_THRESHOLD = 50_000
_REQUIRED_SECTIONS = (
    "Goal",
    "Current state",
    "Decisions",
    "Verified commands / outputs",
    "Avoid repeating",
    "Known issues / caveats",
    "Next action",
)


def _message_text(message: dict[str, Any]) -> str:
    content = message.get("content", "")
    if content is None:
        return ""
    if isinstance(content, str):
        return content
    return str(content)


def _truncate_inline(text: str, limit: int = 600) -> str:
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) <= limit:
        return text
    return text[: limit - 1].rstrip() + "…"


def _bullet(text: str, fallback: str) -> str:
    cleaned = _truncate_inline(text)
    if not cleaned:
        cleaned = fallback
    return f"- {cleaned}"


def _first_content(messages: Iterable[dict[str, Any]], role: str) -> str:
    for message in messages:
        if message.get("role") == role:
            text = _message_text(message).strip()
            if text:
                return text
    return ""


def _last_content(messages: list[dict[str, Any]], role: str) -> str:
    for message in reversed(messages):
        if message.get("role") == role:
            text = _message_text(message).strip()
            if text:
                return text
    return ""


def _tool_name(message: dict[str, Any]) -> str:
    return str(message.get("name") or message.get("tool_name") or "tool")


def _verified_tool_lines(messages: list[dict[str, Any]], limit: int = 5) -> list[str]:
    lines: list[str] = []
    for message in messages:
        if message.get("role") != "tool":
            continue
        text = _message_text(message).strip()
        if not text:
            continue
        name = _tool_name(message)
        first_line = next((line.strip() for line in text.splitlines() if line.strip()), "")
        if first_line:
            lines.append(f"- `{name}`: {_truncate_inline(first_line, 220)}")
        if len(lines) >= limit:
            break
    return lines


def _large_output_notes(
    messages: list[dict[str, Any]],
    large_output_threshold: int,
    limit: int = 5,
) -> list[str]:
    notes: list[str] = []
    for message in messages:
        if message.get("role") != "tool":
            continue
        text = _message_text(message)
        name = _tool_name(message)
        if len(text) > large_output_threshold:
            notes.append(
                f"- {name} produced a large output ({len(text):,} chars). "
                "Do not replay raw large tool outputs; use the saved artifact/path or a targeted read."
            )
        elif "<persisted-output>" in text:
            notes.append(
                f"- `{name}` output was persisted. Reuse the persisted file path instead of re-running broad output."
            )
        if len(notes) >= limit:
            break
    return notes


def _slugify(title: str, fallback: str = "restart-handoff") -> str:
    slug = re.sub(r"[^a-zA-Z0-9]+", "-", title.lower()).strip("-")
    slug = re.sub(r"-+", "-", slug)
    return slug or fallback


def build_restart_handoff(
    messages: list[dict[str, Any]],
    *,
    title: str | None = None,
    session_id: str | None = None,
    now: str | None = None,
    large_output_threshold: int = DEFAULT_LARGE_OUTPUT_THRESHOLD,
) -> str:
    """Build a compact restart handoff markdown document.

    The function is deterministic and intentionally conservative: it does not
    pretend to infer perfect project state. It extracts the opening goal,
    latest assistant state, latest user request as the next action, compact
    tool-output evidence, and explicit anti-repetition warnings for large tool
    results.
    """
    safe_title = (title or "Untitled session").strip() or "Untitled session"
    created = now or datetime.now().replace(microsecond=0).isoformat()
    first_user = _first_content(messages, "user")
    last_user = _last_content(messages, "user")
    last_assistant = _last_content(messages, "assistant")
    verified = _verified_tool_lines(messages)
    avoid = _large_output_notes(messages, large_output_threshold)
    if not avoid:
        avoid = ["- Do not repeat broad discovery or raw log dumps unless the next action requires them."]

    sections = {
        "Goal": _bullet(first_user, "Goal not captured; clarify before continuing."),
        "Current state": _bullet(last_assistant, "Current state not captured; inspect recent outputs before continuing."),
        "Decisions": _bullet(last_assistant, "No explicit decision captured; confirm the chosen direction before making changes."),
        "Verified commands / outputs": "\n".join(verified) if verified else "- No verified tool output captured in this handoff.",
        "Avoid repeating": "\n".join(avoid),
        "Known issues / caveats": "- This is an automatically generated working handoff; verify assumptions before destructive actions.",
        "Next action": _bullet(last_user, "Ask for the next concrete action."),
    }

    lines = [
        f"# Restart handoff: {safe_title}",
        "",
        "Status: working handoff / not a curated PIM note",
        f"Created: {created}",
    ]
    if session_id:
        lines.append(f"Session ID: `{session_id}`")
    lines.append("")

    for section in _REQUIRED_SECTIONS:
        lines.extend([f"## {section}", "", sections[section], ""])

    return "\n".join(lines).rstrip() + "\n"


def default_handoff_dir() -> Path:
    """Return the default local working directory for restart handoffs."""
    return Path.home() / "tmp" / "hermes-handoffs"


def write_restart_handoff(
    *,
    messages: list[dict[str, Any]],
    title: str | None = None,
    session_id: str | None = None,
    base_dir: str | Path | None = None,
    now: str | None = None,
    large_output_threshold: int = DEFAULT_LARGE_OUTPUT_THRESHOLD,
) -> Path:
    """Write a restart handoff markdown file and return its path."""
    created = now or datetime.now().replace(microsecond=0).isoformat()
    dt = datetime.fromisoformat(created)
    directory = Path(base_dir) if base_dir is not None else default_handoff_dir()
    directory.mkdir(parents=True, exist_ok=True)
    slug = _slugify(title or session_id or "restart-handoff")
    path = directory / f"{dt.strftime('%Y%m%d-%H%M%S')}-{slug}.md"
    content = build_restart_handoff(
        messages,
        title=title,
        session_id=session_id,
        now=created,
        large_output_threshold=large_output_threshold,
    )
    path.write_text(content, encoding="utf-8")
    return path
