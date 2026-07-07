import pytest

from gateway.slash_commands import GatewaySlashCommandsMixin


class _Source:
    platform = None


class _Event:
    source = _Source()

    def __init__(self, args=""):
        self._args = args

    def get_command_args(self):
        return self._args


class _Entry:
    session_id = "gateway_session_123"
    display_name = "Gateway Display"


class _SessionStore:
    def get_or_create_session(self, source):
        return _Entry()


class _SessionDB:
    def get_session(self, session_id):
        return {"title": "DB Session Title"}

    def get_messages(self, session_id):
        return [
            {"role": "user", "content": "Investigate gateway token splitting."},
            {"role": "assistant", "content": "Create a handoff note command."},
        ]


class _Runner(GatewaySlashCommandsMixin):
    session_store = _SessionStore()
    _session_db = _SessionDB()


@pytest.mark.asyncio
async def test_gateway_handoff_note_command_writes_restart_handoff(tmp_path, monkeypatch):
    from agent import restart_handoff

    monkeypatch.setattr(restart_handoff, "default_handoff_dir", lambda: tmp_path)
    runner = _Runner()

    result = await runner._handle_handoff_note_command(_Event("Gateway Split"))

    written = list(tmp_path.glob("*-gateway-split.md"))
    assert len(written) == 1
    assert "Investigate gateway token splitting." in written[0].read_text(encoding="utf-8")
    assert "Restart handoff written" in result
    assert str(written[0]) in result


@pytest.mark.asyncio
async def test_gateway_handoff_note_command_reports_empty_history():
    class EmptyDB(_SessionDB):
        def get_messages(self, session_id):
            return []

    class EmptyRunner(_Runner):
        _session_db = EmptyDB()

    result = await EmptyRunner()._handle_handoff_note_command(_Event())

    assert "No conversation history" in result
