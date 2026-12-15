import pytest

from searxngr.console import terminal


@pytest.fixture(autouse=True)
def isolate_searxng_env(monkeypatch):
    """Real credentials in the environment must not change test outcomes."""
    monkeypatch.delenv("SEARXNG_USERNAME", raising=False)
    monkeypatch.delenv("SEARXNG_PASSWORD", raising=False)


@pytest.fixture(autouse=True)
def restore_terminal_state():
    """TerminalState is a process-global; never leak it across tests."""
    result_no_color = terminal.result.no_color
    error_no_color = terminal.error.no_color
    debug = terminal.debug
    history = terminal.result._history
    session = terminal.result._session
    yield
    terminal.result.no_color = result_no_color
    terminal.error.no_color = error_no_color
    terminal.debug = debug
    terminal.result._history = history
    terminal.result._session = session
