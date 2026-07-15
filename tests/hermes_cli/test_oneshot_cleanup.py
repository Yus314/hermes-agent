from types import SimpleNamespace

import pytest

from hermes_cli import oneshot


def test_run_agent_chat_always_shutdowns_on_failure(monkeypatch):
    calls = []

    class Agent:
        def chat(self, _prompt):
            calls.append("chat")
            raise RuntimeError("boom")

    monkeypatch.setattr(
        oneshot,
        "_shutdown_oneshot_agent",
        lambda agent: calls.append(("shutdown", agent)),
        raising=False,
    )
    agent = Agent()

    with pytest.raises(RuntimeError, match="boom"):
        oneshot._run_agent_chat(agent, "hello")

    assert calls == ["chat", ("shutdown", agent)]


def test_shutdown_oneshot_agent_drains_shared_background_resources(monkeypatch):
    calls = []
    agent = SimpleNamespace(
        _session_messages=[{"role": "user", "content": "hello"}],
        shutdown_memory_provider=lambda messages: calls.append(("memory", messages)),
    )

    def shutdown_discovery(*, cancel_discovery):
        calls.append("mcp-discovery")
        cancel_discovery()

    monkeypatch.setattr(
        "hermes_cli.mcp_startup.shutdown_background_mcp_discovery",
        shutdown_discovery,
    )
    monkeypatch.setattr(
        "tools.mcp_tool.shutdown_mcp_servers",
        lambda: calls.append("mcp-servers"),
    )
    monkeypatch.setattr(
        "agent.auxiliary_client.shutdown_cached_clients",
        lambda: calls.append("auxiliary-clients"),
    )

    oneshot._shutdown_oneshot_agent(agent)

    assert calls == [
        "mcp-discovery",
        "mcp-servers",
        "auxiliary-clients",
        ("memory", agent._session_messages),
    ]
