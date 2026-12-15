"""Unit tests for the engine table helpers in searxngr.cli."""

from searxngr.cli import format_reliability


def test_full_reliability_is_green():
    assert format_reliability("100") == "[green]100[/green]"


def test_partial_reliability_is_yellow():
    assert format_reliability("42") == "[yellow]42[/yellow]"


def test_zero_reliability_is_red():
    assert format_reliability("0") == "[red]0[/red]"


def test_non_numeric_reliability_is_shown_verbatim():
    assert format_reliability("N/A") == "N/A"


def test_missing_reliability_renders_nothing():
    assert format_reliability(None) is None
    assert format_reliability("") is None


def test_hostile_reliability_text_is_sanitized():
    assert "\x1b" not in format_reliability("N/A\x1b]52;c;cGF5bG9hZA\x07")
