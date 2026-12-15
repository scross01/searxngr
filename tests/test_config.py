import builtins
import configparser
import os
import re
import tempfile
from unittest.mock import mock_open, patch

import httpx
import pytest

from searxngr.config import SearxngrConfig


class TestSearxngrConfig:
    """Test configuration management functionality"""

    def test_config_initialization_defaults(self):
        """Test configuration initialization with default values"""
        with tempfile.TemporaryDirectory() as temp_dir:
            # Create a mock config file
            config_content = """
[searxngr]
searxng_url = https://searxng.example.com
result_count = 10
safe_search = moderate
expand = false
"""

            with patch("builtins.open", mock_open(read_data=config_content)):
                with patch("os.path.exists", return_value=True):
                    config = SearxngrConfig(config_path=temp_dir)

                    # Verify default values
                    assert config.searxng_url == "https://searxng.example.com"
                    assert config.result_count == 10
                    assert config.safe_search == "moderate"
                    assert config.expand is False

    def test_config_loading(self):
        """Test configuration loading from a file"""
        with tempfile.TemporaryDirectory() as temp_dir:
            # Create a mock config file
            config_content = """
[searxngr]
searxng_url = https://searxng.example.com
result_count = 20
safe_search = strict
expand = true
engines = google duckduckgo
categories = news general
"""

            with patch("builtins.open", mock_open(read_data=config_content)):
                with patch("os.path.exists", return_value=True):
                    config = SearxngrConfig(config_path=temp_dir)

                    # Verify loaded values
                    assert config.searxng_url == "https://searxng.example.com"
                    assert config.result_count == 20
                    assert config.safe_search == "strict"
                    assert config.expand is True
                    assert config.engines == ["google", "duckduckgo"]
                    assert config.categories == ["news", "general"]

    def test_category_validation(self):
        """Test category validation functionality"""
        # Test valid categories
        valid_categories = [
            "general",
            "news",
            "videos",
            "images",
            "music",
            "map",
            "science",
            "it",
            "files",
            "social+media",
        ]
        for category in valid_categories:
            assert SearxngrConfig.validate_category(category) is True

        # Test invalid category
        assert SearxngrConfig.validate_category("invalid_category") is False

    def test_config_helper_methods(self, tmp_path):
        """Test configuration helper methods"""
        parser = configparser.ConfigParser()
        parser["searxngr"] = {
            "test_string": "value",
            "test_string_empty": "",
            "test_int": "42",
            "test_int_empty": "",
            "test_float": "3.14",
            "test_float_empty": "",
            "test_bool_true": "true",
            "test_bool_true2": "True",
            "test_bool_false": "false",
            "test_bool_false2": "False",
            "test_bool_empty": "",
            "test_list": "item1 item2 item3",
            "test_list2": "item1  item2   item3",
            "test_list_csv": "item1, item2, item3",
            "test_list_csv2": "item1,  item2,   item3",
            "test_list_empty": "",
            "test_list_one_item": "item1",
        }

        config = SearxngrConfig(config_path=str(tmp_path), skip_config_creation=True)

        # Test string helper
        result = config.get_config_str(parser, "test_string", "default")
        assert result == "value"

        result = config.get_config_str(parser, "test_string_empty", "default")
        assert result == ""

        # Test int helper
        result = config.get_config_int(parser, "test_int", 10)
        assert result == 42

        result = config.get_config_int(parser, "test_int_empty", 10)
        assert result == 10

        # Test float helper
        result = config.get_config_float(parser, "test_float", 1.0)
        assert result == 3.14

        result = config.get_config_float(parser, "test_float_empty", 1.0)
        assert result == 1.0

        # Test bool helper
        result = config.get_config_bool(parser, "test_bool_true", False)
        assert result is True

        result = config.get_config_bool(parser, "test_bool_false", False)
        assert result is False

        result = config.get_config_bool(parser, "test_bool_true2", False)
        assert result is True

        result = config.get_config_bool(parser, "test_bool_false2", False)
        assert result is False

        result = config.get_config_bool(parser, "test_bool_empty", False)
        assert result is False

        # Test list helper
        result = config.get_config_list(parser, "test_list", None)
        assert result == ["item1", "item2", "item3"]

        result = config.get_config_list(parser, "test_list2", None)
        assert result == ["item1", "item2", "item3"]

        result = config.get_config_list(parser, "test_list_csv", None)
        assert result == ["item1", "item2", "item3"]

        result = config.get_config_list(parser, "test_list_csv2", None)
        assert result == ["item1", "item2", "item3"]

        result = config.get_config_list(parser, "test_list_empty", None)
        assert result is None

        result = config.get_config_list(parser, "test_list_one_item", None)
        assert result == ["item1"]

        # Test default values
        result = config.get_config_str(parser, "nonexistent", "default")
        assert result == "default"

        result = config.get_config_int(parser, "nonexistent", 10)
        assert result == 10

        result = config.get_config_float(parser, "nonexistent", 1.0)
        assert result == 1.0

        result = config.get_config_bool(parser, "nonexistent", False)
        assert result is False

        result = config.get_config_list(parser, "nonexistent", None)
        assert result is None


def test_missing_section_does_not_launch_setup(tmp_path, monkeypatch):
    config_dir = tmp_path / "searxngr"
    config_dir.mkdir()
    config_file = config_dir / "config.ini"
    original = "[other]\nfoo = bar\n"
    config_file.write_text(original, encoding="utf-8")

    created = []
    monkeypatch.setattr(SearxngrConfig, "create_config_file", lambda self: created.append(True))

    config = SearxngrConfig(config_path=str(config_dir), skip_config_creation=True)

    assert config.load_error is not None
    assert created == []
    assert config_file.read_text(encoding="utf-8") == original


def test_docker_config_file_loads():
    from pathlib import Path

    path = Path(__file__).resolve().parents[1] / "docker/config/searxngr/config.ini"
    config = SearxngrConfig(config_file=str(path), skip_config_creation=True)
    assert config.load_error is None
    assert config.searxng_url == "http://searxng:8080/"


def test_invalid_config_domains_fall_back_to_defaults(tmp_path, capsys):
    config_dir = tmp_path / "searxngr"
    config_dir.mkdir()
    (config_dir / "config.ini").write_text(
        """
[searxngr]
searxng_url = https://searxng.example.com
result_count = -1
max_content_words = -3
timeout = -2
retries = 9
safe_search = bogus
""",
        encoding="utf-8",
    )

    config = SearxngrConfig(config_path=str(config_dir), skip_config_creation=True)
    captured = capsys.readouterr()

    assert config.result_count == 10
    assert config.max_content_words == 128
    assert config.http_timeout == 30.0
    assert config.retries == 2
    assert config.safe_search == "strict"
    assert "Warning" in captured.err
    assert captured.out == ""


def test_percent_values_round_trip_literally(tmp_path):
    config_dir = tmp_path / "searxngr"
    config_dir.mkdir()
    config_file = config_dir / "config.ini"
    content = "[searxngr]\nsearxng_url = https://example.com/%20path\nsearxng_password = p%ss%word\nexpand = false\n"
    config_file.write_text(content, encoding="utf-8")

    config = SearxngrConfig(config_path=str(config_dir), config_file=str(config_file), skip_config_creation=True)

    assert config.load_error is None
    assert config.searxng_url == "https://example.com/%20path"
    assert config.searxng_password == "p%ss%word"
    assert config.expand is False
    assert config_file.read_text(encoding="utf-8") == content


def test_explicit_false_boolean_is_preserved_with_true_default(tmp_path):
    config = SearxngrConfig(config_path=str(tmp_path), skip_config_creation=True)
    parser = configparser.ConfigParser(interpolation=None)
    parser.read_dict({"searxngr": {"test_bool_false": "false"}})

    assert config.get_config_bool(parser, "test_bool_false", True) is False


def test_malformed_numeric_and_domain_values_warn_to_stderr(tmp_path, capsys):
    config_dir = tmp_path / "searxngr"
    config_dir.mkdir()
    (config_dir / "config.ini").write_text(
        """
[searxngr]
searxng_url = https://searxng.example.com
result_count = not-a-number
timeout = not-a-float
safe_search = bogus
expand = not-a-bool
""",
        encoding="utf-8",
    )

    config = SearxngrConfig(config_path=str(config_dir), skip_config_creation=True)
    captured = capsys.readouterr()

    assert config.result_count == 10
    assert config.http_timeout == 30.0
    assert config.safe_search == "strict"
    assert config.expand is False
    assert "Error" in captured.err or "Warning" in captured.err
    assert captured.out == ""


def test_non_utf8_config_file_reports_load_error(tmp_path):
    config_dir = tmp_path / "searxngr"
    config_dir.mkdir()
    (config_dir / "config.ini").write_bytes(b"[searxngr]\nsearxng_url = http://x\n\xff\xfe\n")

    config = SearxngrConfig(config_path=str(config_dir), skip_config_creation=True)

    assert config.load_error is not None
    assert "config.ini" in config.load_error


def test_invalid_http_method_falls_back_to_default(tmp_path, capsys):
    config_dir = tmp_path / "searxngr"
    config_dir.mkdir()
    (config_dir / "config.ini").write_text(
        "[searxngr]\nsearxng_url = https://searxng.example.com\nhttp_method = FOO\n",
        encoding="utf-8",
    )

    config = SearxngrConfig(config_path=str(config_dir), skip_config_creation=True)
    captured = capsys.readouterr()

    assert config.http_method == "GET"
    assert "Warning" in captured.err


def test_setup_probe_client_is_context_managed():
    with patch("searxngr.config.httpx.Client") as client_cls:
        enter_client = client_cls.return_value.__enter__.return_value
        enter_client.get.return_value.json.return_value = {}

        valid, message = SearxngrConfig.validate_searxng_url(
            SearxngrConfig.__new__(SearxngrConfig),
            "https://example.com",
            True,
        )

    assert valid is True
    assert message == ""
    client_cls.return_value.__exit__.assert_called_once()


def _http_status_error() -> httpx.HTTPStatusError:
    request = httpx.Request("GET", "https://example.com")
    response = httpx.Response(500, request=request)
    return httpx.HTTPStatusError("bad", request=request, response=response)


def test_create_config_wizard_writes_loadable_config(tmp_path, monkeypatch):
    config_dir = tmp_path / "searxngr"
    config = SearxngrConfig(config_path=str(config_dir), skip_config_creation=True)

    answers = iter(["https://example.com", ""])
    monkeypatch.setattr(builtins, "input", lambda prompt="": next(answers))
    monkeypatch.setattr(SearxngrConfig, "validate_searxng_url", lambda self, url, verify_ssl: (True, ""))
    monkeypatch.setattr("searxngr.config.validate_url_handler", lambda handler: True)

    with pytest.raises(SystemExit) as exc_info:
        config.create_config_file()

    assert exc_info.value.code == 0
    assert (config_dir / "config.ini").exists()

    loaded = SearxngrConfig(config_path=str(config_dir), skip_config_creation=True)
    assert loaded.load_error is None
    assert loaded.searxng_url == "https://example.com"


@pytest.mark.parametrize(
    ("exc_factory", "fragment"),
    [
        (lambda: httpx.ConnectError("refused"), "Could not connect"),
        (lambda: httpx.TimeoutException("slow"), "timed out"),
        (_http_status_error, "HTTP 500"),
        (lambda: RuntimeError("boom"), "Unable to access JSON API"),
    ],
    ids=["connect", "timeout", "status", "generic"],
)
def test_validate_searxng_url_failure_branches(exc_factory, fragment):
    with patch("searxngr.config.httpx.Client") as client_cls:
        client_cls.return_value.__enter__.return_value.get.side_effect = exc_factory()

        valid, message = SearxngrConfig.validate_searxng_url(
            SearxngrConfig.__new__(SearxngrConfig),
            "https://example.com",
            True,
        )

    assert valid is False
    assert message
    assert fragment in message


def test_wizard_probe_failure_exits_without_writing(tmp_path, monkeypatch):
    config_dir = tmp_path / "searxngr"
    config = SearxngrConfig(config_path=str(config_dir), skip_config_creation=True)

    answers = iter(["https://example.com", ""])
    monkeypatch.setattr(builtins, "input", lambda prompt="": next(answers))

    with patch("searxngr.config.httpx.Client") as client_cls:
        client_cls.return_value.__enter__.return_value.get.side_effect = httpx.ConnectError("refused")

        with pytest.raises(SystemExit) as exc_info:
            config.create_config_file()

    assert exc_info.value.code == 1
    assert not (config_dir / "config.ini").exists()


def test_wizard_handler_fallback_prompt_writes_resolved_handler(tmp_path, monkeypatch):
    config_dir = tmp_path / "searxngr"
    config = SearxngrConfig(config_path=str(config_dir), skip_config_creation=True)

    answers = iter(["http://example.com", "custom"])
    monkeypatch.setattr(builtins, "input", lambda prompt="": next(answers))
    monkeypatch.setattr(SearxngrConfig, "validate_searxng_url", lambda self, url, verify_ssl: (True, ""))
    monkeypatch.setattr("searxngr.config.validate_url_handler", lambda handler: False)
    monkeypatch.setattr("searxngr.config.shutil.which", lambda command: "/usr/bin/custom")

    with pytest.raises(SystemExit) as exc_info:
        config.create_config_file()

    assert exc_info.value.code == 0
    written = (config_dir / "config.ini").read_text(encoding="utf-8")
    assert "url_handler = /usr/bin/custom" in written


def test_template_keys_are_loaded(tmp_path, monkeypatch):
    config_dir = tmp_path / "searxngr"
    config = SearxngrConfig(config_path=str(config_dir), skip_config_creation=True)

    answers = iter(["https://example.com", ""])
    monkeypatch.setattr(builtins, "input", lambda prompt="": next(answers))
    monkeypatch.setattr(SearxngrConfig, "validate_searxng_url", lambda self, url, verify_ssl: (True, ""))
    monkeypatch.setattr("searxngr.config.validate_url_handler", lambda handler: True)

    with pytest.raises(SystemExit):
        config.create_config_file()

    written = (config_dir / "config.ini").read_text(encoding="utf-8")
    parser = configparser.ConfigParser(interpolation=None)
    parser.read_string(written)
    loaded = SearxngrConfig(config_path=str(config_dir), skip_config_creation=True)

    aliases = {"timeout": "http_timeout"}
    for key in parser["searxngr"]:
        assert aliases.get(key, key) in vars(loaded)
    for key in re.findall(r"^\s*#?\s*([a-z_]+)\s*=", written, re.MULTILINE):
        assert aliases.get(key, key) in vars(loaded), key


def test_unreadable_config_file_reports_load_error(tmp_path, monkeypatch):
    config_dir = tmp_path / "searxngr"
    config_dir.mkdir()
    config_file = config_dir / "config.ini"
    config_file.write_text("[searxngr]\nsearxng_url = http://x\n", encoding="utf-8")

    real_open = open

    def failing_open(path, *args, **kwargs):
        if str(path) == str(config_file):
            raise PermissionError(13, "Permission denied", str(config_file))
        return real_open(path, *args, **kwargs)

    monkeypatch.setattr("searxngr.config.open", failing_open, raising=False)
    config = SearxngrConfig(config_path=str(config_dir), skip_config_creation=True)

    assert config.load_error is not None
    assert "Permission denied" in config.load_error


def test_wizard_eof_exits_cleanly(tmp_path, monkeypatch, capsys):
    config_dir = tmp_path / "searxngr"
    config_dir.mkdir()

    def raise_eof(prompt=""):
        raise EOFError

    monkeypatch.setattr(builtins, "input", raise_eof)
    with pytest.raises(SystemExit) as excinfo:
        SearxngrConfig(config_path=str(config_dir), skip_config_creation=False)

    assert excinfo.value.code == 1
    assert "No input available" in capsys.readouterr().err
    assert not (config_dir / "config.ini").exists()


def test_env_vars_override_config(tmp_path, monkeypatch):
    config_dir = tmp_path / "searxngr"
    config_dir.mkdir()
    (config_dir / "config.ini").write_text(
        "[searxngr]\nsearxng_url = http://x\nsearxng_username = file-user\nsearxng_password = file-pass\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("SEARXNG_USERNAME", "env-user")
    monkeypatch.setenv("SEARXNG_PASSWORD", "env-pass")

    config = SearxngrConfig(config_path=str(config_dir), skip_config_creation=True)

    assert config.searxng_username == "env-user"
    assert config.searxng_password == "env-pass"


def test_env_vars_absent_uses_config(tmp_path, monkeypatch):
    monkeypatch.delenv("SEARXNG_USERNAME", raising=False)
    monkeypatch.delenv("SEARXNG_PASSWORD", raising=False)
    config_dir = tmp_path / "searxngr"
    config_dir.mkdir()
    (config_dir / "config.ini").write_text(
        "[searxngr]\nsearxng_url = http://x\nsearxng_username = file-user\nsearxng_password = file-pass\n",
        encoding="utf-8",
    )

    config = SearxngrConfig(config_path=str(config_dir), skip_config_creation=True)

    assert config.searxng_username == "file-user"
    assert config.searxng_password == "file-pass"


def test_partial_env_var_falls_back_per_field(tmp_path, monkeypatch):
    monkeypatch.setenv("SEARXNG_USERNAME", "env-user")
    monkeypatch.delenv("SEARXNG_PASSWORD", raising=False)
    config_dir = tmp_path / "searxngr"
    config_dir.mkdir()
    (config_dir / "config.ini").write_text(
        "[searxngr]\nsearxng_url = http://x\nsearxng_username = file-user\nsearxng_password = file-pass\n",
        encoding="utf-8",
    )

    config = SearxngrConfig(config_path=str(config_dir), skip_config_creation=True)

    assert config.searxng_username == "env-user"
    assert config.searxng_password == "file-pass"


@pytest.mark.skipif(os.name != "posix", reason="POSIX permission bits")
def test_insecure_config_permissions_warn_when_credentials_present(tmp_path, capsys):
    config_dir = tmp_path / "searxngr"
    config_dir.mkdir()
    config_file = config_dir / "config.ini"
    config_file.write_text("[searxngr]\nsearxng_url = http://x\nsearxng_password = secret\n", encoding="utf-8")
    config_file.chmod(0o644)

    SearxngrConfig(config_path=str(config_dir), skip_config_creation=True)

    assert "chmod 600" in capsys.readouterr().err


@pytest.mark.skipif(os.name != "posix", reason="POSIX permission bits")
def test_secure_config_permissions_are_silent(tmp_path, capsys):
    config_dir = tmp_path / "searxngr"
    config_dir.mkdir()
    config_file = config_dir / "config.ini"
    config_file.write_text("[searxngr]\nsearxng_url = http://x\nsearxng_password = secret\n", encoding="utf-8")
    config_file.chmod(0o600)

    SearxngrConfig(config_path=str(config_dir), skip_config_creation=True)

    assert "chmod 600" not in capsys.readouterr().err


@pytest.mark.skipif(os.name != "posix", reason="POSIX permission bits")
def test_insecure_config_permissions_without_credentials_are_silent(tmp_path, capsys):
    config_dir = tmp_path / "searxngr"
    config_dir.mkdir()
    config_file = config_dir / "config.ini"
    config_file.write_text("[searxngr]\nsearxng_url = http://x\n", encoding="utf-8")
    config_file.chmod(0o644)

    SearxngrConfig(config_path=str(config_dir), skip_config_creation=True)

    assert "chmod 600" not in capsys.readouterr().err


def test_empty_url_handler_falls_back_to_platform_default(tmp_path, monkeypatch):
    monkeypatch.setattr("searxngr.config.platform.system", lambda: "Darwin")
    config_file = tmp_path / "config.ini"
    config_file.write_text("[searxngr]\nurl_handler =\n", encoding="utf-8")
    config = SearxngrConfig(config_file=str(config_file), skip_config_creation=True)
    assert config.url_handler == "open"


def test_wizard_writes_to_relative_config_path_once(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    config = SearxngrConfig(config_path=".config/searxngr", skip_config_creation=True)

    answers = iter(["https://example.com", ""])
    monkeypatch.setattr(builtins, "input", lambda prompt="": next(answers))
    monkeypatch.setattr(SearxngrConfig, "validate_searxng_url", lambda self, url, verify_ssl: (True, ""))
    monkeypatch.setattr("searxngr.config.validate_url_handler", lambda handler: True)

    with pytest.raises(SystemExit) as exc_info:
        config.create_config_file()

    assert exc_info.value.code == 0
    assert (tmp_path / ".config" / "searxngr" / "config.ini").exists()
    assert not (tmp_path / ".config" / "searxngr" / ".config").exists()


@pytest.mark.skipif(os.name != "posix", reason="POSIX permission bits")
def test_writable_config_permissions_warn_without_credentials(tmp_path, capsys):
    config_dir = tmp_path / "searxngr"
    config_dir.mkdir()
    config_file = config_dir / "config.ini"
    config_file.write_text("[searxngr]\nsearxng_url = http://x\n", encoding="utf-8")
    config_file.chmod(0o666)

    SearxngrConfig(config_path=str(config_dir), skip_config_creation=True)

    err = capsys.readouterr().err
    assert "writable by group/others" in err
    assert "chmod 600" in err


def test_wizard_reprompts_on_unbalanced_quote(tmp_path, monkeypatch, capsys):
    config_dir = tmp_path / "searxngr"
    config = SearxngrConfig(config_path=str(config_dir), skip_config_creation=True)

    answers = iter(["https://example.com", "", 'open "', "custom"])
    monkeypatch.setattr(builtins, "input", lambda prompt="": next(answers))
    monkeypatch.setattr(SearxngrConfig, "validate_searxng_url", lambda self, url, verify_ssl: (True, ""))
    monkeypatch.setattr("searxngr.config.validate_url_handler", lambda handler: False)
    monkeypatch.setattr("searxngr.config.shutil.which", lambda command: "/usr/bin/custom")

    with pytest.raises(SystemExit) as exc_info:
        config.create_config_file()

    assert exc_info.value.code == 0
    written = (config_dir / "config.ini").read_text(encoding="utf-8")
    assert "url_handler = /usr/bin/custom" in written
    assert "Check your quotes" in capsys.readouterr().out


def test_wizard_keyboard_interrupt_exits_cleanly(tmp_path, monkeypatch, capsys):
    config_dir = tmp_path / "searxngr"
    config_dir.mkdir()

    def raise_interrupt(prompt=""):
        raise KeyboardInterrupt

    monkeypatch.setattr(builtins, "input", raise_interrupt)
    with pytest.raises(SystemExit) as excinfo:
        SearxngrConfig(config_path=str(config_dir), skip_config_creation=False)

    assert excinfo.value.code == 1
    assert "Interrupted" in capsys.readouterr().err
    assert not (config_dir / "config.ini").exists()
