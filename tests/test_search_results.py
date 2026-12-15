import os
from unittest.mock import patch

import pytest
from rich.text import Text

from searxngr.formatter import print_results


class TestSearchResults:
    """Test search results processing and display functionality"""

    def setup_method(self):
        """Set up test fixtures"""
        self.sample_results = [
            {
                "title": "Test Result 1",
                "url": "https://example.com/result1",
                "content": "<p>This is a test result with some content to display.</p>",
                "engine": "testengine",
                "template": None,
                "category": "general",
                "engines": ["testengine", "otherengine"],
                "publishedDate": None,
            },
            {
                "title": "News Result",
                "url": "https://news.example.com/article",
                "content": "<p>This is a news article with content that might need to be truncated when displayed.</p>",
                "engine": "testengine",
                "template": None,
                "category": "news",
                "engines": ["testengine"],
                "publishedDate": "2023-01-15T10:30:00Z",
            },
            {
                "title": "Image Result",
                "url": "https://images.example.com/photo",
                "content": "<p>Image search result</p>",
                "engine": "testengine",
                "template": None,
                "category": "images",
                "engines": ["testengine"],
                "publishedDate": None,
                "source": "Image Source",
                "resolution": "1920x1080",
                "img_src": "https://example.com/image.jpg",
            },
            {
                "title": "Video Result",
                "url": "https://videos.example.com/watch",
                "content": "<p>Video search result</p>",
                "engine": "testengine",
                "template": None,
                "category": "videos",
                "engines": ["testengine"],
                "publishedDate": None,
                "author": "Video Author",
                "length": 122.0,
            },
        ]

    @patch("searxngr.formatter.console")
    @patch("searxngr.formatter.os.get_terminal_size")
    def test_print_results_basic(self, mock_terminal_size, mock_console):
        """Test basic result printing functionality"""
        # Mock terminal size
        mock_terminal_size.return_value = os.terminal_size((80, 24))

        print_results(self.sample_results[:1], count=1)

        # Verify that console.print was called
        mock_console.print.assert_called()

        # Check that basic result elements were printed
        call_args = mock_console.print.call_args_list
        assert any("Test Result 1" in str(call) for call in call_args)
        assert any("example.com" in str(call) for call in call_args)
        assert any("testengine" in str(call) for call in call_args)

    @pytest.mark.parametrize(
        ("content", "max_words", "expected"),
        [
            # Exactly max_content_words: untouched.
            pytest.param("alpha beta gamma", 3, "alpha beta gamma", id="exactly-n"),
            # One over the limit: N words plus the " ..." marker.
            pytest.param("alpha beta gamma delta", 3, "alpha beta gamma ...", id="n-plus-one"),
            # 0 short-circuits before the length comparison: never truncated.
            pytest.param("alpha beta gamma delta", 0, "alpha beta gamma delta", id="zero-disables"),
            # Multi-paragraph HTML: html2text joins paragraphs with newlines, which
            # must count as word separators too.
            pytest.param("<p>alpha beta</p><p>gamma delta</p>", 3, "alpha beta gamma ...", id="multiline-n-plus-one"),
            pytest.param("<p>alpha beta</p><p>gamma delta</p>", 4, "alpha beta gamma delta", id="multiline-exactly-n"),
        ],
    )
    @patch("searxngr.formatter.console")
    @patch("searxngr.formatter.os.get_terminal_size")
    def test_print_results_truncates_content_at_word_boundary(
        self, mock_terminal_size, mock_console, content, max_words, expected
    ):
        """Content is truncated to exactly max_content_words, with an explicit marker"""
        mock_terminal_size.return_value = os.terminal_size((80, 24))
        result = dict(self.sample_results[0], content=content)

        print_results([result], count=1, max_content_words=max_words)

        content_lines = [
            call.args[0]
            for call in mock_console.print.call_args_list
            if call.args and call.kwargs.get("markup") is False and call.kwargs.get("highlight") is False
        ]
        assert " ".join(line.strip() for line in content_lines).strip() == expected

    @patch("searxngr.formatter.console")
    @patch("searxngr.formatter.os.get_terminal_size")
    def test_print_results_with_expand(self, mock_terminal_size, mock_console):
        """Test result printing with expand option"""
        # Mock terminal size
        mock_terminal_size.return_value = os.terminal_size((80, 24))

        print_results(self.sample_results[:1], count=1, expand=True)

        # Verify that console.print was called
        mock_console.print.assert_called()

        # Check that full URL was printed
        call_args = mock_console.print.call_args_list
        assert any("https://example.com/result1" in str(call) for call in call_args)

    @patch("searxngr.formatter.console")
    @patch("searxngr.formatter.os.get_terminal_size")
    def test_print_results_news_category(self, mock_terminal_size, mock_console):
        """Test result printing for news category with date"""
        # Mock terminal size
        mock_terminal_size.return_value = os.terminal_size((80, 24))

        print_results(self.sample_results[1:2], count=1)

        # Verify that console.print was called
        mock_console.print.assert_called()

        # Check that news details were printed
        call_args = mock_console.print.call_args_list
        assert any("News Result" in str(call) for call in call_args)
        assert any("example.com" in str(call) for call in call_args)
        # Check that published date was formatted (could be different format)
        assert any("2023" in str(call) for call in call_args)

    @pytest.mark.parametrize(
        "published_date",
        [
            pytest.param("2026-12-14T09:30:00+00:00", id="iso-with-offset"),
            pytest.param("Mon, 14 Dec 2026 09:30:00 GMT", id="rfc-2822"),
            pytest.param("2026-12-14", id="bare-date"),
        ],
    )
    @patch("searxngr.formatter.console")
    @patch("searxngr.formatter.os.get_terminal_size")
    def test_print_results_news_published_date_formats(self, mock_terminal_size, mock_console, published_date):
        """The date formats servers actually send all render a date line"""
        mock_terminal_size.return_value = os.terminal_size((80, 24))
        result = dict(self.sample_results[1], publishedDate=published_date)

        print_results([result], count=1)

        date_lines = [
            call.args[0]
            for call in mock_console.print.call_args_list
            if call.args and isinstance(call.args[0], str) and "[cyan dim]" in call.args[0]
        ]
        assert date_lines, f"no date line rendered for {published_date!r}"
        assert any("2026" in line for line in date_lines)

    @patch("searxngr.formatter.console")
    @patch("searxngr.formatter.os.get_terminal_size")
    def test_print_results_invalid_published_date_does_not_crash(self, mock_terminal_size, mock_console):
        """An unparseable date is skipped silently outside debug mode"""
        mock_terminal_size.return_value = os.terminal_size((80, 24))
        result = dict(self.sample_results[1], publishedDate="not a date")

        with patch("searxngr.formatter.terminal.debug", False):
            print_results([result], count=1)

        mock_console.print.assert_called()
        printed = "\n".join(str(arg) for call in mock_console.print.call_args_list for arg in call.args)
        assert "News Result" in printed
        assert "[cyan dim]" not in printed

    @patch("searxngr.formatter.console")
    @patch("searxngr.formatter.os.get_terminal_size")
    def test_print_results_images_category(self, mock_terminal_size, mock_console):
        """Test result printing for images category"""
        # Mock terminal size
        mock_terminal_size.return_value = os.terminal_size((80, 24))

        print_results(self.sample_results[2:3], count=1)

        # Verify that console.print was called
        mock_console.print.assert_called()

        # Check that image details were printed
        call_args = mock_console.print.call_args_list
        assert any("Image Result" in str(call) for call in call_args)
        assert any("1920x1080" in str(call) for call in call_args)
        assert any("Image Source" in str(call) for call in call_args)
        assert any("https://example.com/image.jpg" in str(call) for call in call_args)

    @patch("searxngr.formatter.console")
    @patch("searxngr.formatter.os.get_terminal_size")
    def test_print_results_videos_category(self, mock_terminal_size, mock_console):
        """Test result printing for videos category"""
        # Mock terminal size
        mock_terminal_size.return_value = os.terminal_size((80, 24))

        print_results(self.sample_results[3:4], count=1)

        # Verify that console.print was called
        mock_console.print.assert_called()

        # Check that video details were printed
        call_args = mock_console.print.call_args_list
        assert any("Video Result" in str(call) for call in call_args)
        assert any("Video Author" in str(call) for call in call_args)
        assert any("02:02" in str(call) for call in call_args)  # Formatted length

    @pytest.mark.parametrize(
        ("overrides", "expected"),
        [
            pytest.param(
                {
                    "category": "music",
                    "author": "Music Author",
                    "length": 125.0,
                    "publishedDate": "2023-01-15T10:30:00Z",
                },
                ["02:05", "Music Author"],
                id="music-with-fields",
            ),
            pytest.param({"category": "music"}, [], id="music-without-fields"),
            pytest.param(
                {
                    "category": "map",
                    "address": {
                        "house_number": "12",
                        "road": "Main Street",
                        "locality": "Springfield",
                        "postcode": "12345",
                        "country": "USA",
                    },
                    "latitude": 48.8566,
                    "longitude": 2.3522,
                },
                ["12 Main Street", "Springfield, 12345", "USA", "48.8566", "2.3522"],
                id="map-with-address",
            ),
            pytest.param({"category": "map"}, [], id="map-without-address"),
            pytest.param(
                {
                    "category": "science",
                    "journal": "Journal Name",
                    "publisher": "Publisher Name",
                    "publishedDate": "2023-01-15T10:30:00Z",
                },
                ["Journal Name", "Publisher Name"],
                id="science-with-fields",
            ),
            pytest.param({"category": "science"}, [], id="science-without-fields"),
            pytest.param(
                {
                    "category": "files",
                    "template": "torrent.html",
                    "magnetlink": "magnet:?xt=urn:btih:abc123",
                    "seed": 10,
                    "leech": 5,
                    "filesize": "1.5 GB",
                },
                ["magnet:?xt=urn:btih:abc123", "1.5 GB", "↑10 seeders", "↓5 leechers"],
                id="files-torrent",
            ),
            pytest.param(
                {
                    "category": "files",
                    "template": "files.html",
                    "metadata": "Metadata text",
                    "size": "2 MB",
                },
                ["2 MB", "Metadata text"],
                id="files-html",
            ),
            pytest.param(
                {"category": "files", "template": "torrent.html"},
                [],
                id="files-torrent-without-fields",
            ),
            pytest.param(
                {"category": "files", "template": "unknown.html"},
                [],
                id="files-unknown-template",
            ),
            pytest.param(
                {"category": "social media", "publishedDate": "2023-01-15T10:30:00Z"},
                ["2023"],
                id="social-media-with-date",
            ),
            pytest.param({"category": "social media"}, [], id="social-media-without-date"),
            # "it" has no rendering branch today; it must render the base row without crashing.
            pytest.param({"category": "it"}, [], id="it"),
        ],
    )
    @patch("searxngr.formatter.console")
    @patch("searxngr.formatter.os.get_terminal_size")
    def test_print_results_category_branches(self, mock_terminal_size, mock_console, overrides, expected):
        """Every category branch renders, with and without its optional fields"""
        mock_terminal_size.return_value = os.terminal_size((80, 24))
        result = dict(self.sample_results[0], **overrides)

        print_results([result], count=1)

        printed = "\n".join(str(arg) for call in mock_console.print.call_args_list for arg in call.args)
        assert "Test Result 1" in printed
        for fragment in expected:
            assert fragment in printed

    @pytest.mark.parametrize("overrides", [{"category": "map"}, {"category": "map", "address": {}}])
    @patch("searxngr.formatter.console")
    @patch("searxngr.formatter.os.get_terminal_size")
    def test_map_without_metadata_prints_nothing_extra(self, mock_terminal_size, mock_console, overrides):
        """Missing address fields and coordinates must not render as None or blank lines"""
        mock_terminal_size.return_value = os.terminal_size((80, 24))

        print_results([dict(self.sample_results[0], **overrides)], count=1)

        printed = "\n".join(str(arg) for call in mock_console.print.call_args_list for arg in call.args)
        assert "None" not in printed

    @patch("searxngr.formatter.console")
    @patch("searxngr.formatter.os.get_terminal_size")
    def test_malformed_url_does_not_crash(self, mock_terminal_size, mock_console):
        """A malformed URL must not abort the whole result listing"""
        mock_terminal_size.return_value = os.terminal_size((80, 24))

        result = {
            "title": "Malformed URL",
            "url": "http://[::1",
            "content": "<p>content</p>",
            "engine": "testengine",
            "category": "general",
        }
        print_results([result], count=1, expand=True)

        mock_console.print.assert_called()

    @patch("searxngr.formatter.console")
    @patch("searxngr.formatter.os.get_terminal_size")
    def test_hostile_url_is_not_a_link(self, mock_terminal_size, mock_console):
        """A URL carrying control characters must never become a hyperlink"""
        mock_terminal_size.return_value = os.terminal_size((80, 24))

        result = {
            "title": "Hostile URL",
            # http(s) so the scheme check passes: only the control-character check can suppress the link
            "url": "https://example.com/\x1b]0;x\x1b\\",
            "content": "",
            "engine": "testengine",
            "category": "general",
        }
        print_results([result], count=1, expand=True)

        texts = [
            call.args[0] for call in mock_console.print.call_args_list if call.args and isinstance(call.args[0], Text)
        ]
        assert texts
        assert all("link" not in str(t.style) for t in texts)
        assert all("\x1b" not in t.plain for t in texts)

    @patch("searxngr.formatter.console")
    @patch("searxngr.formatter.os.get_terminal_size")
    def test_http_url_is_a_link(self, mock_terminal_size, mock_console):
        """An ordinary http(s) URL is still rendered as a hyperlink"""
        mock_terminal_size.return_value = os.terminal_size((80, 24))

        result = {
            "title": "Plain URL",
            "url": "https://example.com/x",
            "content": "",
            "engine": "testengine",
            "category": "general",
        }
        print_results([result], count=1, expand=True)

        styles = [
            str(call.args[0].style)
            for call in mock_console.print.call_args_list
            if call.args and isinstance(call.args[0], Text)
        ]
        assert any("link https://example.com/x" in style for style in styles)

    @patch("searxngr.formatter.console")
    @patch("searxngr.formatter.os.get_terminal_size")
    def test_hostile_remote_text_is_sanitized(self, mock_terminal_size, mock_console):
        """Control characters from remote text must not reach the terminal"""
        mock_terminal_size.return_value = os.terminal_size((80, 24))

        result = {
            "title": "\x1b[2JHostile title",
            "url": "https://example.com/x",
            "content": "<p>\x1b[2JHostile content</p>",
            "engine": "\x1b]0;x\x1b\\testengine",
            "category": "general",
        }
        print_results([result], count=1)

        args = [call.args[0] for call in mock_console.print.call_args_list if call.args]
        texts = [a for a in args if isinstance(a, Text)]
        assert all("\x1b" not in t.plain for t in texts)
        assert all("\x1b" not in str(a) for a in args)
