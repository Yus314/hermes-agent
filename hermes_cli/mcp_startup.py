"""Shared CLI/TUI-safe helpers for background MCP discovery."""

from __future__ import annotations

import threading
from collections.abc import Callable
from typing import Optional

_mcp_discovery_lock = threading.Lock()
_mcp_discovery_started = False
_mcp_discovery_shutdown = False
_mcp_discovery_shutdown_event = threading.Event()
_mcp_discovery_thread: Optional[threading.Thread] = None


def _has_configured_mcp_servers() -> bool:
    """Cheap config probe so non-MCP users avoid importing the MCP stack."""
    try:
        from hermes_cli.config import read_raw_config

        mcp_servers = (read_raw_config() or {}).get("mcp_servers")
        return isinstance(mcp_servers, dict) and len(mcp_servers) > 0
    except Exception:
        # Be conservative: if config probing fails, try discovery in the
        # background so startup still can't block.
        return True


def start_background_mcp_discovery(*, logger, thread_name: str) -> None:
    """Spawn one shared background MCP discovery thread for this process."""
    global _mcp_discovery_started, _mcp_discovery_thread

    with _mcp_discovery_lock:
        if _mcp_discovery_shutdown or _mcp_discovery_started:
            return
        _mcp_discovery_started = True
        if not _has_configured_mcp_servers():
            return

        def _discover() -> None:
            try:
                from tools.mcp_tool import discover_mcp_tools

                discover_mcp_tools(cancel_event=_mcp_discovery_shutdown_event)
            except Exception:
                logger.debug("Background MCP tool discovery failed", exc_info=True)

        thread = threading.Thread(
            target=_discover,
            name=thread_name,
            daemon=True,
        )
        _mcp_discovery_thread = thread
        thread.start()


def wait_for_mcp_discovery(timeout: float = 0.75) -> None:
    """Briefly wait for background MCP discovery before the first tool snapshot."""
    thread = _mcp_discovery_thread
    if thread is None or not thread.is_alive():
        return
    thread.join(timeout=timeout)


def shutdown_background_mcp_discovery(
    *, cancel_discovery: Optional[Callable[[], None]] = None
) -> None:
    """Prevent new discovery, cancel its backend, then join the worker."""
    global _mcp_discovery_shutdown, _mcp_discovery_thread

    with _mcp_discovery_lock:
        _mcp_discovery_shutdown = True
        _mcp_discovery_shutdown_event.set()
        thread = _mcp_discovery_thread

    def _cancel() -> None:
        if cancel_discovery is None:
            return
        try:
            cancel_discovery()
        except BaseException:
            pass

    # Discovery may be blocked on the process-global MCP event loop. Tear that
    # backend down before joining so shutdown itself can unblock the worker.
    _cancel()

    if thread is not None and thread is not threading.current_thread():
        thread.join()

    # The worker may have created its backend after the first cancellation but
    # before observing shutdown. A second idempotent teardown closes that race.
    _cancel()

    with _mcp_discovery_lock:
        if _mcp_discovery_thread is thread:
            _mcp_discovery_thread = None
