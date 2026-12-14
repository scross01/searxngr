import io
import os

from rich.console import Console

import searxngr.formatter as formatter
from searxngr.formatter import print_results


def test_print_results_does_not_mutate_engine_list(capsys):
    result = {
        "title": "Example",
        "url": "https://example.com",
        "engine": "google",
        "engines": ["google", "brave"],
        "content": "",
    }

    print_results([result], count=1, max_content_words=0)

    assert result["engines"] == ["google", "brave"]
    output = capsys.readouterr().out
    assert "google" in output
    assert "brave" in output


def test_remote_markup_is_rendered_literally(capsys):
    result = {
        "title": "[bold]literal[/bold]",
        "url": "https://example.com",
        "engine": "google",
        "engines": ["google"],
        "content": "[i]content[/i]",
    }

    print_results([result], count=1, max_content_words=0)

    output = capsys.readouterr().out
    assert "[bold]literal[/bold]" in output
    assert "[i]content[/i]" in output


def _render_expand(url, monkeypatch, width=40):
    """Render one expanded result through a forced-terminal console."""
    buffer = io.StringIO()
    console = Console(file=buffer, width=width, force_terminal=True)
    monkeypatch.setattr(formatter, "console", console)
    monkeypatch.setattr(os, "get_terminal_size", lambda *args: os.terminal_size((width, 24)))

    print_results(
        [{"title": "Example", "url": url, "engine": "google", "engines": ["google"], "content": ""}],
        count=1,
        expand=True,
        max_content_words=0,
    )
    return buffer.getvalue()


def test_expand_url_is_clickable_hyperlink(monkeypatch):
    """Regression: expanded URLs keep an OSC-8 hyperlink target across wraps.

    Plan 022 replaced the old ``[link=url]url[/link]`` markup with plain
    text, so long URLs wrapped without a clickable target and the visible
    click area no longer matched the full URL.
    """
    url = "https://example.com/some/long/path/that/wraps/around/the/terminal/width"

    output = _render_expand(url, monkeypatch)

    assert "\x1b]8" in output
    assert url in output
    # Legacy link styling: bright blue + underline (Rich's default link look).
    assert "\x1b[4;94m" in output


def test_expand_markup_url_stays_literal(monkeypatch):
    """A remote URL containing markup renders as data with its own link only."""
    url = "https://example.com/[bold]x[/bold]y"

    output = _render_expand(url, monkeypatch)

    assert "[bold]x[/bold]y" in output
    assert "\x1b[1m" not in output
    assert "\x1b]8" in output


def test_narrow_terminal_and_optional_fields_do_not_crash(monkeypatch):
    monkeypatch.setattr(os, "get_terminal_size", lambda *args: os.terminal_size((1, 24)))
    result = {
        "title": "Narrow",
        "url": "https://example.com",
        "engine": "google",
        "engines": ["google"],
        "content": "word " * 20,
        "category": "map",
        "address": "not-a-dict",
    }

    print_results([result], count=1, max_content_words=0)
