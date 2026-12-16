import subprocess
from unittest.mock import MagicMock, patch

import pytest

from searxngr.urls import open_url


class TestOpenUrl:
    """Test open_url function"""

    @patch("searxngr.urls.subprocess.run")
    @patch("searxngr.urls.terminal.error")
    def test_open_url_success(self, mock_error, mock_run):
        """Test open_url succeeds with valid handler and URL"""
        mock_run.return_value = MagicMock()
        result = open_url("https://example.com", "open")
        assert result is True
        mock_run.assert_called_once()

    @patch("searxngr.urls.subprocess.run")
    @patch("searxngr.urls.terminal.error")
    def test_open_url_file_not_found(self, mock_error, mock_run):
        """Test open_url handles FileNotFoundError"""
        mock_run.side_effect = FileNotFoundError("Command not found")
        result = open_url("https://example.com", "nonexistent_cmd")
        assert result is False
        mock_error.print.assert_called_once()
        call_args = mock_error.print.call_args[0][0]
        assert "Warning" in call_args
        assert "not found" in call_args.lower()

    @patch("searxngr.urls.subprocess.run")
    @patch("searxngr.urls.terminal.error")
    def test_open_url_permission_error(self, mock_error, mock_run):
        """A handler without execute permission must not escape as a traceback"""
        mock_run.side_effect = PermissionError("Permission denied")
        result = open_url("https://example.com", "/opt/opener")
        assert result is False
        mock_error.print.assert_called_once()
        assert "Error opening URL" in mock_error.print.call_args[0][0]

    @patch("searxngr.urls.subprocess.run")
    @patch("searxngr.urls.terminal.error")
    def test_open_url_called_process_error(self, mock_error, mock_run):
        """Test open_url handles CalledProcessError"""
        mock_run.side_effect = subprocess.CalledProcessError(1, "cmd")
        result = open_url("https://example.com", "open")
        assert result is False
        mock_error.print.assert_called_once()
        call_args = mock_error.print.call_args[0][0]
        assert "Error" in call_args

    @patch("searxngr.urls.subprocess.run")
    @patch("searxngr.urls.terminal.error")
    def test_open_url_command_constructed_correctly(self, mock_error, mock_run):
        """Test open_url constructs command correctly"""
        mock_run.return_value = MagicMock()
        open_url("https://example.com", "open")
        mock_run.assert_called_once()
        called_command = mock_run.call_args[0][0]
        assert called_command == ["open", "https://example.com"]

    @pytest.mark.parametrize("url", ["file:///etc/passwd", "--some-flag", "magnet:?xt=urn:btih:xyz", ""])
    @patch("searxngr.urls.subprocess.run")
    @patch("searxngr.urls.terminal.error")
    def test_open_url_refuses_non_http_urls(self, mock_error, mock_run, url):
        """Remote result URLs outside the http(s) allowlist are refused
        before any process is spawned"""
        result = open_url(url, "open")
        assert result is False
        mock_run.assert_not_called()
        call_args = mock_error.print.call_args[0][0]
        assert "Refusing to open" in call_args

    @patch("searxngr.urls.subprocess.run")
    @patch("searxngr.urls.terminal.error")
    def test_open_url_rejects_non_string_url(self, mock_error, mock_run):
        assert open_url(["https://example.com"], "open") is False
        mock_run.assert_not_called()

    @patch("searxngr.urls.subprocess.run")
    @patch("searxngr.urls.terminal.error")
    def test_open_url_quoted_path_with_spaces(self, mock_error, mock_run):
        result = open_url("https://example.com", '"/opt/my browser/opener"')
        assert result is True
        assert mock_run.call_args.args[0] == ["/opt/my browser/opener", "https://example.com"]

    @patch("searxngr.urls.subprocess.run")
    @patch("searxngr.urls.terminal.error")
    def test_open_url_rejects_empty_handler(self, mock_error, mock_run):
        assert open_url("https://example.com", "") is False
        assert open_url("https://example.com", None) is False
        mock_run.assert_not_called()

    @patch("searxngr.urls.subprocess.run")
    @patch("searxngr.urls.terminal.error")
    def test_open_url_rejects_malformed_handler(self, mock_error, mock_run):
        assert open_url("https://example.com", 'open "') is False
        mock_run.assert_not_called()
        assert "Invalid URL handler" in mock_error.print.call_args[0][0]
