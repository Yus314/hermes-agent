from pathlib import Path

from cli import HermesCLI


def test_cli_handoff_note_command_writes_restart_handoff(tmp_path, monkeypatch, capsys):
    from agent import restart_handoff

    monkeypatch.setattr(restart_handoff, "default_handoff_dir", lambda: tmp_path)
    cli = HermesCLI.__new__(HermesCLI)
    cli.session_id = "session_cli_123"
    cli.conversation_history = [
        {"role": "user", "content": "Investigate token savings."},
        {"role": "assistant", "content": "Use handoffs for heavy work."},
    ]

    assert cli._handle_handoff_note_command("/handoff-note Token Saving Plan") is True

    written = list(Path(tmp_path).glob("*-token-saving-plan.md"))
    assert len(written) == 1
    assert "Investigate token savings." in written[0].read_text(encoding="utf-8")
    output = capsys.readouterr().out
    assert "Restart handoff written" in output
    assert str(written[0]) in output


def test_cli_handoff_note_command_reports_empty_history(capsys):
    cli = HermesCLI.__new__(HermesCLI)
    cli.session_id = "session_empty"
    cli.conversation_history = []

    assert cli._handle_handoff_note_command("/handoff-note") is True

    output = capsys.readouterr().out
    assert "No conversation history" in output
