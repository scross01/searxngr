import os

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
