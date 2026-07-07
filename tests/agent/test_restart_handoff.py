from pathlib import Path

from agent.restart_handoff import build_restart_handoff, write_restart_handoff


def test_build_restart_handoff_includes_required_sections_and_next_action():
    messages = [
        {"role": "user", "content": "Investigate Hermes token usage and implement splitting."},
        {"role": "assistant", "content": "We decided to add a restart handoff command first."},
        {"role": "tool", "name": "terminal", "content": "pytest tests/agent/test_restart_handoff.py -q\n1 passed"},
        {"role": "user", "content": "Proceed with implementation."},
    ]

    content = build_restart_handoff(
        messages,
        title="Hermes heavy task splitting",
        session_id="sess_1234567890",
    )

    assert content.startswith("# Restart handoff: Hermes heavy task splitting")
    for section in [
        "## Goal",
        "## Current state",
        "## Decisions",
        "## Verified commands / outputs",
        "## Avoid repeating",
        "## Known issues / caveats",
        "## Next action",
    ]:
        assert section in content
    assert "Investigate Hermes token usage" in content
    assert "We decided to add a restart handoff command first." in content
    assert "pytest tests/agent/test_restart_handoff.py -q" in content
    assert "Proceed with implementation." in content


def test_build_restart_handoff_records_large_output_as_avoid_repeating():
    messages = [
        {"role": "user", "content": "Debug this."},
        {"role": "tool", "name": "terminal", "content": "x" * 60_001},
    ]

    content = build_restart_handoff(
        messages,
        title="Large output case",
        session_id="sess_large",
        large_output_threshold=50_000,
    )

    assert "terminal produced a large output" in content
    assert "Do not replay raw large tool outputs" in content


def test_write_restart_handoff_uses_slugged_file_and_writes_content(tmp_path):
    path = write_restart_handoff(
        messages=[{"role": "user", "content": "Create a handoff file."}],
        title="Hermes: Heavy Task Splitting!",
        session_id="abcdef1234567890",
        base_dir=tmp_path,
        now="2026-07-02T13:00:00",
    )

    assert path.parent == tmp_path
    assert path.name == "20260702-130000-hermes-heavy-task-splitting.md"
    text = path.read_text(encoding="utf-8")
    assert "Session ID: `abcdef1234567890`" in text
    assert "Create a handoff file." in text
