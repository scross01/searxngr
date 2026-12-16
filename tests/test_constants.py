import argparse
from unittest.mock import MagicMock, patch

import pytest

from searxngr.constants import (
    SAFE_SEARCH_OPTIONS,
    SEARXNG_CATEGORIES,
    TIME_RANGE_OPTIONS,
)
from searxngr.engines import parse_engine_command, validate_engines
from searxngr.validation import (
    bounded_retry_int,
    is_valid_safe_search,
    non_negative_int,
    positive_finite_float,
    resolve_time_range,
    split_command,
    validate_result_url,
    validate_url_handler,
    validate_url_syntax,
)


class TestConstants:
    """Test constants module functionality"""

    def test_parse_engine_command_plain(self):
        """Test parsing plain engine names"""
        to_add, to_remove, replacement_list, has_modifiers = parse_engine_command("google duckduckgo")
        assert to_add == []
        assert to_remove == []
        assert replacement_list == ["google", "duckduckgo"]
        assert has_modifiers is False

    def test_parse_engine_command_with_add(self):
        """Test parsing engines with + prefix"""
        to_add, to_remove, replacement_list, has_modifiers = parse_engine_command("+google +bing")
        assert to_add == ["google", "bing"]
        assert to_remove == []
        assert replacement_list == []
        assert has_modifiers is True

    def test_parse_engine_command_with_remove(self):
        """Test parsing engines with - prefix"""
        to_add, to_remove, replacement_list, has_modifiers = parse_engine_command("-google -bing")
        assert to_add == []
        assert to_remove == ["google", "bing"]
        assert replacement_list == []
        assert has_modifiers is True

    def test_parse_engine_command_mixed(self):
        """Test parsing engines with mixed modifiers"""
        to_add, to_remove, replacement_list, has_modifiers = parse_engine_command("google +bing -duckduckgo")
        assert to_add == ["bing"]
        assert to_remove == ["duckduckgo"]
        assert replacement_list == ["google"]
        assert has_modifiers is True

    def test_parse_engine_command_comma_separated(self):
        """Test parsing comma-separated engine names"""
        to_add, to_remove, replacement_list, has_modifiers = parse_engine_command("google, duckduckgo, brave")
        assert to_add == []
        assert to_remove == []
        assert replacement_list == ["google", "duckduckgo", "brave"]
        assert has_modifiers is False

    def test_validate_url_handler_valid(self):
        """Test validate_url_handler with valid command"""
        with patch("shutil.which") as mock_which:
            mock_which.return_value = "/usr/bin/open"
            result = validate_url_handler("open")
            assert result is True

    def test_validate_url_handler_invalid(self):
        """Test validate_url_handler with invalid command"""
        with patch("shutil.which") as mock_which:
            mock_which.return_value = None
            result = validate_url_handler("nonexistent_command_12345")
            assert result is False

    def test_validate_url_handler_with_args(self):
        """Test validate_url_handler with command and arguments"""
        with patch("shutil.which") as mock_which:
            mock_which.return_value = "/usr/bin/xdg-open"
            result = validate_url_handler("xdg-open https://example.com")
            assert result is True

    @pytest.mark.parametrize(
        "url",
        [
            "https://searxng.example.com",
            "http://127.0.0.1:8080",
            "https://searxng.home.lan/search",
            "HTTPS://EXAMPLE.COM",
        ],
    )
    def test_validate_url_syntax_accepts_valid(self, url):
        """Instance URLs with http(s) scheme and a hostname are valid"""
        assert validate_url_syntax(url) is True

    @pytest.mark.parametrize(
        "url",
        [
            "https:/searxng.home.lan",  # missing slash: host lands in path
            "notaurl",
            "ftp://example.com",
            "file:///etc/passwd",
            "//example.com",
            "/search",
            "",
            "http://localhost:bad",
            "http://localhost:99999",
        ],
    )
    def test_validate_url_syntax_rejects_invalid(self, url):
        """Typos, wrong schemes, and scheme-less URLs are rejected"""
        assert validate_url_syntax(url) is False

    @pytest.mark.parametrize(
        "url",
        [
            "https://example.com",
            "http://example.com/a?b=c&d=e",
            "HTTPS://EXAMPLE.COM/path",
        ],
    )
    def test_validate_result_url_accepts_http_https(self, url):
        """Result URLs from remote engines: http(s) are openable"""
        assert validate_result_url(url) is True

    @pytest.mark.parametrize(
        "url",
        [
            "file:///etc/passwd",  # local scheme handler
            "smb://server/share",  # network share handler
            "magnet:?xt=urn:btih:xyz",  # external app handler
            "ftp://example.com/file",
            "javascript:alert(1)",
            "--some-flag",  # argv-flag-shaped
            "-o Pen」tra missing",  # argv-flag-shaped with non-ascii
            "",
        ],
    )
    def test_validate_result_url_rejects_non_http(self, url):
        """Non-http(s) schemes and flag-shaped strings are refused"""
        assert validate_result_url(url) is False

    @pytest.mark.parametrize(
        "url",
        [
            ["https://example.com"],  # non-string remote value
            "https://example.com\x00suffix",  # NUL
            "https://example.com\x1b[31m",  # ESC / ANSI
            "https://example.com\x9d0;title\x9c",  # 8-bit OSC ... ST
        ],
    )
    def test_validate_result_url_rejects_non_string_and_control_chars(self, url):
        """Remote URL values must be strings without terminal control bytes"""
        assert validate_result_url(url) is False

    def test_validate_engines_success(self):
        """Test validate_engines with valid engines"""
        mock_client = MagicMock()
        mock_client.engines.return_value = [
            {"name": "google"},
            {"name": "duckduckgo"},
            {"name": "brave"},
        ]

        valid, invalid = validate_engines(["google", "duckduckgo", "invalid_engine"], mock_client)

        assert valid == ["google", "duckduckgo"]
        assert invalid == ["invalid_engine"]

    def test_validate_engines_all_invalid(self):
        """Test validate_engines with all invalid engines"""
        mock_client = MagicMock()
        mock_client.engines.return_value = [
            {"name": "google"},
            {"name": "duckduckgo"},
        ]

        valid, invalid = validate_engines(["invalid1", "invalid2"], mock_client)

        assert valid == []
        assert invalid == ["invalid1", "invalid2"]

    def test_validate_engines_failure_goes_to_stderr(self, capsys):
        """Fetch failure diagnostics go to stderr, never stdout (JSON purity)"""
        mock_client = MagicMock()
        mock_client.engines.side_effect = RuntimeError("boom")

        valid, invalid = validate_engines(["google"], mock_client)

        assert valid == ["google"]
        assert invalid == []
        captured = capsys.readouterr()
        assert captured.out == ""
        assert "Could not fetch available engines" in captured.err
        assert "Engine validation skipped" in captured.err

    def test_safe_search_options(self):
        """Test SAFE_SEARCH_OPTIONS values"""
        assert SAFE_SEARCH_OPTIONS["none"] == "0"
        assert SAFE_SEARCH_OPTIONS["moderate"] == "1"
        assert SAFE_SEARCH_OPTIONS["strict"] == "2"

    def test_time_range_options(self):
        """Test TIME_RANGE_OPTIONS values"""
        assert "day" in TIME_RANGE_OPTIONS
        assert "week" in TIME_RANGE_OPTIONS
        assert "month" in TIME_RANGE_OPTIONS
        assert "year" in TIME_RANGE_OPTIONS

    @pytest.mark.parametrize(
        ("value", "expected"),
        [("day", "day"), ("week", "week"), ("month", "month"), ("year", "year")],
    )
    def test_resolve_time_range_accepts_long(self, value, expected):
        """Long time range names resolve unchanged"""
        assert resolve_time_range(value) == (expected, None)

    @pytest.mark.parametrize(
        ("value", "expected"),
        [("d", "day"), ("w", "week"), ("m", "month"), ("y", "year")],
    )
    def test_resolve_time_range_accepts_short(self, value, expected):
        """Short time range aliases resolve to their long form"""
        assert resolve_time_range(value) == (expected, None)

    def test_resolve_time_range_rejects_invalid(self):
        """Invalid time ranges return an error instead of a normalized value"""
        normalized, error = resolve_time_range("decade")
        assert normalized is None
        assert error is not None
        assert "Invalid time range 'decade'" in error
        assert "day, week, month, year" in error

    @pytest.mark.parametrize("value", ["none", "moderate", "strict"])
    def test_is_valid_safe_search_accepts_known(self, value):
        """Known safe-search levels are valid"""
        assert is_valid_safe_search(value) is True

    @pytest.mark.parametrize("value", ["off", "", "STRICT", "0"])
    def test_is_valid_safe_search_rejects_unknown(self, value):
        """Unknown safe-search levels are invalid"""
        assert is_valid_safe_search(value) is False

    def test_searxng_categories(self):
        """Test SEARXNG_CATEGORIES values"""
        assert "general" in SEARXNG_CATEGORIES
        assert "news" in SEARXNG_CATEGORIES
        assert "images" in SEARXNG_CATEGORIES
        assert "videos" in SEARXNG_CATEGORIES
        assert "science" in SEARXNG_CATEGORIES


def test_split_command_posix(monkeypatch):
    monkeypatch.setattr("searxngr.validation.platform.system", lambda: "Darwin")
    assert split_command("/usr/bin/custom --flag") == ["/usr/bin/custom", "--flag"]


def test_split_command_windows_quoted_path(monkeypatch):
    monkeypatch.setattr("searxngr.validation.platform.system", lambda: "Windows")
    assert split_command('"C:\\Program Files\\Firefox\\firefox.exe"') == ["C:\\Program Files\\Firefox\\firefox.exe"]


def test_split_command_empty():
    assert split_command("") == []


@pytest.mark.parametrize(
    ("converter", "value"),
    [
        (non_negative_int, "abc"),
        (non_negative_int, "-1"),
        (positive_finite_float, "abc"),
        (positive_finite_float, "0"),
        (positive_finite_float, "nan"),
        (bounded_retry_int, "abc"),
        (bounded_retry_int, "6"),
    ],
)
def test_argument_converters_reject_invalid_values(converter, value):
    with pytest.raises(argparse.ArgumentTypeError):
        converter(value)


@pytest.mark.parametrize("url", ["http://[::1"])
def test_url_validators_reject_unparseable_url(url):
    assert validate_url_syntax(url) is False
    assert validate_result_url(url) is False


def test_argument_converters_accept_valid_values():
    assert non_negative_int("3") == 3
    assert positive_finite_float("2.5") == 2.5
    assert bounded_retry_int("0") == 0


@pytest.mark.parametrize("handler", ["", 'open "'])
def test_validate_url_handler_rejects_empty_or_malformed(handler):
    assert validate_url_handler(handler) is False
