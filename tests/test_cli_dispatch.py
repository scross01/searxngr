"""Dispatch-branch tests for ``searxngr.cli.main``.

Everything runs in-process: the SearXNG client, ``open_url``, ``subprocess.run``
and the config wizard are patched, so no network, browser or editor is needed.
"""

import subprocess
import sys
from unittest.mock import MagicMock

import pytest

from searxngr import cli
from searxngr.client import SearXNGError
from searxngr.config import ConfigError, SearxngrConfig
from searxngr.console import terminal


@pytest.fixture(autouse=True)
def isolated_terminal(tmp_path, monkeypatch):
    """Isolate the config directory and restore the global terminal state."""
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    config_dir = tmp_path / "searxngr"
    config_dir.mkdir()
    (config_dir / "config.ini").write_text(
        "[searxngr]\nsearxng_url = http://127.0.0.1:1\nurl_handler =\n",
        encoding="utf-8",
    )
    saved = (terminal.debug, terminal.result.no_color, terminal.error.no_color)
    yield
    terminal.debug, terminal.result.no_color, terminal.error.no_color = saved


def run_main(monkeypatch, argv, *, engines=None, categories=None, search=None):
    """Run ``main()`` with a mocked client and return ``(exit_code, client)``."""
    search = [] if search is None else search
    client = MagicMock()
    client.engines.return_value = [] if engines is None else engines
    client.categories.return_value = {} if categories is None else categories
    client.search.return_value = search
    monkeypatch.setattr(cli, "SearXNGClient", MagicMock(return_value=client))
    monkeypatch.setattr(sys, "argv", ["searxngr", "--searxng-url", "http://127.0.0.1:1", *argv])
    with pytest.raises(SystemExit) as excinfo:
        cli.main()
    return excinfo.value.code, client


def test_first_opens_first_result(monkeypatch):
    open_url = MagicMock()
    monkeypatch.setattr(cli, "open_url", open_url)

    code, _ = run_main(monkeypatch, ["--first", "query"], search=[{"url": "https://example.com/one"}])

    assert code == 0
    assert open_url.call_count == 1
    assert open_url.call_args.args[0] == "https://example.com/one"


def test_lucky_opens_exactly_one_result(monkeypatch):
    open_url = MagicMock()
    monkeypatch.setattr(cli, "open_url", open_url)

    results = [{"url": f"https://example.com/{i}"} for i in range(5)]
    code, _ = run_main(monkeypatch, ["--lucky", "query"], search=results)

    assert code == 0
    assert open_url.call_count == 1
    assert open_url.call_args.args[0] in {r["url"] for r in results}


@pytest.mark.parametrize("flag", ["--first", "--lucky"])
def test_open_failure_exits_nonzero(monkeypatch, flag):
    monkeypatch.setattr(cli, "open_url", MagicMock(return_value=False))
    code, _ = run_main(monkeypatch, [flag, "query"], search=[{"url": "https://example.com/one"}])
    assert code == 1


@pytest.mark.parametrize("flag", ["--first", "--lucky"])
def test_no_results_exits_nonzero_without_prompt(monkeypatch, flag):
    code, _ = run_main(monkeypatch, [flag, "query"], search=[])
    assert code == 1


def test_config_with_existing_file_invokes_editor(monkeypatch, tmp_path):
    subprocess_run = MagicMock()
    monkeypatch.setattr(cli.subprocess, "run", subprocess_run)
    monkeypatch.setenv("EDITOR", "vim")

    code, _ = run_main(monkeypatch, ["--config"])

    assert code == 0
    config_file = str(tmp_path / "searxngr" / "config.ini")
    assert subprocess_run.call_count == 1
    assert subprocess_run.call_args.args[0] == ["vim", config_file]


def test_config_with_missing_file_enters_wizard(monkeypatch, tmp_path):
    (tmp_path / "searxngr" / "config.ini").unlink()
    create_config_file = MagicMock()
    monkeypatch.setattr(SearxngrConfig, "create_config_file", create_config_file)

    code, _ = run_main(monkeypatch, ["--config"])

    assert code == 0
    assert create_config_file.called


def test_config_wizard_failure_exits_one(monkeypatch, tmp_path, capsys):
    (tmp_path / "searxngr" / "config.ini").unlink()
    monkeypatch.setattr(SearxngrConfig, "create_config_file", MagicMock(side_effect=ConfigError("boom")))

    code, _ = run_main(monkeypatch, ["--config"])

    assert code == 1
    assert "boom" in capsys.readouterr().err


@pytest.mark.parametrize(
    ("system", "fallback"),
    [("Linux", "xdg-open"), ("Darwin", "open"), ("Windows", "notepad")],
)
def test_config_editor_fallback_per_platform(monkeypatch, tmp_path, system, fallback):
    monkeypatch.delenv("EDITOR", raising=False)
    monkeypatch.setattr(cli.platform, "system", lambda: system)
    which = MagicMock(return_value=f"/usr/bin/{fallback}")
    monkeypatch.setattr(cli.shutil, "which", which)
    subprocess_run = MagicMock()
    monkeypatch.setattr(cli.subprocess, "run", subprocess_run)

    code, _ = run_main(monkeypatch, ["--config"])

    assert code == 0
    which.assert_called_once_with(fallback)
    config_file = str(tmp_path / "searxngr" / "config.ini")
    assert subprocess_run.call_args.args[0] == [fallback, config_file]


def test_config_no_editor_found_exits_one(monkeypatch):
    monkeypatch.delenv("EDITOR", raising=False)
    monkeypatch.setattr(cli.platform, "system", lambda: "Darwin")
    monkeypatch.setattr(cli.shutil, "which", MagicMock(return_value=None))

    code, _ = run_main(monkeypatch, ["--config"])

    assert code == 1


def test_list_engines_prints_table(monkeypatch, capsys):
    engines = [
        {
            "name": "google",
            "url": "https://google.com",
            "bangs": ["!g"],
            "categories": ["general"],
            "reliability": "100",
            "errors": None,
        }
    ]

    code, client = run_main(monkeypatch, ["--list-engines"], engines=engines)

    assert code == 0
    client.engines.assert_called_once_with()
    assert "google" in capsys.readouterr().out


def test_list_categories_prints_table(monkeypatch, capsys):
    categories = {"general": {"google", "bing"}}

    code, client = run_main(monkeypatch, ["--list-categories"], categories=categories)

    assert code == 0
    client.categories.assert_called_once_with()
    assert "general" in capsys.readouterr().out


def test_list_engines_strips_terminal_controls(monkeypatch, capsys):
    engines = [
        {
            "name": "evil\x1b]52;c;cGF5bG9hZA\x07",
            "url": "https://evil.example/\x1b[2J",
            "bangs": ["!e"],
            "categories": ["general"],
            "reliability": "N/A\x1b[31m",
            "errors": "boom\x1b]0;title\x07",
        }
    ]

    code, _ = run_main(monkeypatch, ["--list-engines"], engines=engines)

    assert code == 0
    out = capsys.readouterr().out
    assert "\x1b" not in out
    assert "evil" in out


def test_news_and_videos_conflict(monkeypatch, capsys):
    code, client = run_main(monkeypatch, ["--news", "--videos", "query"])

    assert code == 1
    client.search.assert_not_called()
    assert "can only use one of" in capsys.readouterr().err


@pytest.mark.parametrize("flags", [["-F", "-N"], ["-M", "-V"], ["--social", "--files"]])
def test_conflicting_category_shortcuts_are_rejected(monkeypatch, capsys, flags):
    code, client = run_main(monkeypatch, [*flags, "query"])
    assert code == 1
    assert "can only use one of" in capsys.readouterr().err
    client.search.assert_not_called()


def test_invalid_c_is_ignored_when_a_shortcut_overrides_it(monkeypatch):
    code, client = run_main(monkeypatch, ["-c", "bogus", "-F", "query"], search=[])
    assert code == 0
    assert client.search.call_args.kwargs["categories"] == ["files"]


@pytest.mark.parametrize(
    ("flag", "expected_categories", "expected_safe_search"),
    [
        ("-F", ["files"], None),
        ("-M", ["music"], None),
        ("-N", ["news"], None),
        ("-S", ["social+media"], None),
        ("-V", ["videos"], None),
        ("--unsafe", None, "none"),
    ],
)
def test_category_and_safety_overrides(monkeypatch, flag, expected_categories, expected_safe_search):
    code, client = run_main(monkeypatch, ["--np", flag, "query"])

    assert code == 0
    kwargs = client.search.call_args.kwargs
    assert kwargs["categories"] == expected_categories
    if expected_safe_search is not None:
        assert kwargs["safe_search"] == expected_safe_search


def test_load_error_exits_before_search(monkeypatch, tmp_path):
    (tmp_path / "searxngr" / "config.ini").write_text("this is not an ini file\n", encoding="utf-8")

    code, client = run_main(monkeypatch, ["query"])

    assert code == 1
    client.search.assert_not_called()


def test_version_exits_before_config_load(monkeypatch, capsys):
    monkeypatch.setattr(cli, "SearxngrConfig", MagicMock(side_effect=AssertionError("config loaded")))
    monkeypatch.setattr(sys, "argv", ["searxngr", "--version"])

    with pytest.raises(SystemExit) as excinfo:
        cli.main()

    assert excinfo.value.code == 0
    assert capsys.readouterr().out.strip() == cli.__version__


@pytest.mark.parametrize("argv", [[], ["--json"]])
def test_missing_query_is_a_usage_error(monkeypatch, capsys, argv):
    code, client = run_main(monkeypatch, argv)

    captured = capsys.readouterr()
    assert code == 2
    assert captured.out == ""
    assert captured.err.startswith("usage: searxngr")
    client.search.assert_not_called()


@pytest.mark.parametrize("flag", ["--first", "--lucky"])
def test_first_lucky_without_url_exits_nonzero(monkeypatch, flag):
    code, _ = run_main(monkeypatch, [flag, "query"], search=[{"title": "no url"}])
    assert code == 1


def test_unsafe_overrides_invalid_safe_search(monkeypatch):
    code, client = run_main(monkeypatch, ["--np", "--unsafe", "--safe-search", "bogus", "query"], search=[])

    assert code == 0
    assert client.search.call_args.kwargs["safe_search"] == "none"


def test_missing_instance_url_exits_one(monkeypatch, tmp_path):
    (tmp_path / "searxngr" / "config.ini").write_text("[searxngr]\n", encoding="utf-8")
    monkeypatch.setattr(sys, "argv", ["searxngr", "query"])

    with pytest.raises(SystemExit) as excinfo:
        cli.main()

    assert excinfo.value.code == 1


def test_invalid_safe_search_exits_one(monkeypatch, capsys):
    code, _ = run_main(monkeypatch, ["--safe-search", "bogus", "query"])

    assert code == 1
    assert "Invalid safe search" in capsys.readouterr().err


def test_invalid_time_range_exits_one(monkeypatch, capsys):
    code, _ = run_main(monkeypatch, ["--time-range", "bogus", "query"])

    assert code == 1
    assert "Invalid time range" in capsys.readouterr().err


def test_debug_prints_config(monkeypatch, capsys):
    code, _ = run_main(monkeypatch, ["--np", "-d", "query"], search=[])

    assert code == 0
    assert "Config: Namespace" in capsys.readouterr().err


def test_config_editor_not_found_exits_one(monkeypatch):
    monkeypatch.setenv("EDITOR", "vim")
    monkeypatch.setattr(cli.subprocess, "run", MagicMock(side_effect=FileNotFoundError()))

    code, _ = run_main(monkeypatch, ["--config"])

    assert code == 1


def test_config_editor_failure_exits_one(monkeypatch):
    monkeypatch.setenv("EDITOR", "vim")
    monkeypatch.setattr(cli.subprocess, "run", MagicMock(side_effect=subprocess.CalledProcessError(1, "vim")))

    code, _ = run_main(monkeypatch, ["--config"])

    assert code == 1


def test_config_editor_unknown_platform_exits_one(monkeypatch):
    monkeypatch.delenv("EDITOR", raising=False)
    monkeypatch.setattr(cli.platform, "system", lambda: "Plan9")
    monkeypatch.setattr(cli.shutil, "which", MagicMock(return_value=None))

    code, _ = run_main(monkeypatch, ["--config"])

    assert code == 1


@pytest.mark.parametrize("flag", ["--list-engines", "--list-categories"])
def test_list_fetch_failure_exits_one(monkeypatch, capsys, flag):
    client = MagicMock()
    client.engines.side_effect = SearXNGError("boom")
    client.categories.side_effect = SearXNGError("boom")
    monkeypatch.setattr(cli, "SearXNGClient", MagicMock(return_value=client))
    monkeypatch.setattr(sys, "argv", ["searxngr", "--searxng-url", "http://127.0.0.1:1", flag])

    with pytest.raises(SystemExit) as excinfo:
        cli.main()

    assert excinfo.value.code == 1
    assert "boom" in capsys.readouterr().err


def test_invalid_url_handler_warns_but_continues(monkeypatch, capsys):
    monkeypatch.setattr(cli, "validate_url_handler", MagicMock(return_value=False))

    code, client = run_main(monkeypatch, ["--np", "--url-handler", "custom", "query"], search=[])

    assert code == 0
    assert "not found or not executable" in capsys.readouterr().err
    client.search.assert_called_once()


def test_partial_credentials_warn(monkeypatch, tmp_path, capsys):
    (tmp_path / "searxngr" / "config.ini").write_text(
        "[searxngr]\nsearxng_url = http://x\nsearxng_username = user\n", encoding="utf-8"
    )

    code, _ = run_main(monkeypatch, ["--np", "query"], search=[])

    assert code == 0
    assert "Basic auth needs both" in capsys.readouterr().err


@pytest.mark.parametrize(
    ("instance_url", "warns"),
    [("http://public.example", True), ("http://127.0.0.1:8080", False), ("https://public.example", False)],
)
def test_credentials_over_plain_http_warn(monkeypatch, tmp_path, capsys, instance_url, warns):
    (tmp_path / "searxngr" / "config.ini").write_text(
        "[searxngr]\nsearxng_url = http://x\nsearxng_username = user\nsearxng_password = pass\n",
        encoding="utf-8",
    )

    code, _ = run_main(monkeypatch, ["--np", "--searxng-url", instance_url, "query"], search=[])

    assert code == 0
    assert ("plain http" in capsys.readouterr().err) is warns
