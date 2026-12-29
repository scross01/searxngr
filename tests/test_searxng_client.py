from urllib.parse import parse_qs

import httpx
import pytest

from searxngr.client import SearXNGClient, SearXNGEngineError
from searxngr.constants import SAFE_SEARCH_OPTIONS

BASE_URL = "https://searxng.example.com"


class TestSearXNGClient:
    """Test SearXNG client functionality"""

    @pytest.fixture
    def client_factory(self):
        clients = []

        def make(responses, **options):
            requests = []
            responses_iter = iter(responses)

            def handler(request):
                requests.append(request)
                response = next(responses_iter)
                if isinstance(response, Exception):
                    raise response
                if isinstance(response, int):
                    return httpx.Response(response, request=request)
                return httpx.Response(200, json=response, request=request)

            client = SearXNGClient(BASE_URL, **options)
            client.client.close()
            client.client = httpx.Client(transport=httpx.MockTransport(handler))
            clients.append(client)
            return client, requests

        yield make
        for client in clients:
            client.client.close()

    def test_client_initialization(self):
        """Test client initialization with default parameters"""
        client = SearXNGClient(url=BASE_URL)
        try:
            assert client.url == BASE_URL
            assert client.username is None
            assert client.password is None
            assert client.verify_ssl is True
            assert client.timeout == 30
            assert "User-Agent" in client.default_headers
        finally:
            client.close()

    def test_client_initialization_with_auth(self):
        """Test client initialization with authentication"""
        client = SearXNGClient(url=BASE_URL, username="testuser", password="testpass")
        try:
            assert client.username == "testuser"
            assert client.password == "testpass"
        finally:
            client.close()

    def test_client_creation_with_socks_proxy_env(self, monkeypatch):
        """A SOCKS proxy in the environment must not break client creation.

        Regression test: httpx raises ImportError at client creation when a
        SOCKS proxy is configured but the socksio package is missing.
        """
        monkeypatch.setenv("all_proxy", "socks5://127.0.0.1:1080")
        monkeypatch.setenv("ALL_PROXY", "socks5://127.0.0.1:1080")
        client = SearXNGClient(url=BASE_URL)
        client.close()

    def test_get_request(self, client_factory):
        """Test GET request functionality"""
        client, requests = client_factory([200])

        response = client.get("/test")

        assert response.status_code == 200
        assert requests[0].method == "GET"
        assert requests[0].url.path == "/test"

    def test_post_request(self, client_factory):
        """Test POST request functionality"""
        client, requests = client_factory([200])

        response = client.post("/test", data={"key": "value"})

        assert response.status_code == 200
        assert requests[0].method == "POST"
        assert requests[0].content == b"key=value"

    def test_search_get_method(self, client_factory):
        """Test search functionality with GET method"""
        result = {
            "title": "Test Result",
            "url": "https://example.com/test",
            "content": "Test content",
            "engine": "testengine",
        }
        client, requests = client_factory([{"results": [result]}])

        results = client.search(
            query="test query",
            categories=["general"],
            engines=["testengine"],
            safe_search="moderate",
            http_method="GET",
        )

        assert results == [result]
        params = dict(requests[0].url.params)
        assert params["q"] == "test query"
        assert params["categories"] == "general"
        assert params["safesearch"] == SAFE_SEARCH_OPTIONS["moderate"]
        assert "engines" not in params

    def test_search_post_method(self, client_factory):
        """Test search functionality with POST method"""
        result = {
            "title": "Test Result",
            "url": "https://example.com/test",
            "content": "Test content",
            "engine": "testengine",
        }
        client, requests = client_factory([{"results": [result]}])

        results = client.search(
            query="test query",
            categories=["general"],
            engines=["testengine"],
            safe_search="strict",
            http_method="POST",
        )

        assert results == [result]
        body = parse_qs(requests[0].content.decode())
        assert body["q"] == ["test query"]
        assert body["categories"] == ["general"]
        assert "engines" not in body
        assert body["safesearch"] == [SAFE_SEARCH_OPTIONS["strict"]]

    def test_search_with_site_filter(self, client_factory):
        """Test search functionality with site filter"""
        client, requests = client_factory([{"results": []}])

        client.search(query="test query", site="example.com", http_method="GET")

        assert dict(requests[0].url.params)["q"] == "site:example.com test query"

    def test_search_with_time_range(self, client_factory):
        """Test search functionality with time range filter"""
        client, requests = client_factory([{"results": []}])

        client.search(query="test query", time_range="week", http_method="GET")

        assert dict(requests[0].url.params)["time_range"] == "week"

    def test_empty_results_handling(self, client_factory):
        """Test handling of empty search results"""
        client, _ = client_factory([{"results": []}])

        results = client.search(query="test query")

        assert results == []

    def test_unresponsive_engines_handling(self, client_factory):
        """Test handling of unresponsive engines"""
        client, _ = client_factory(
            [{"results": [], "unresponsive_engines": [["engine1", "timeout"], ["engine2", "error"]]}]
        )

        with pytest.raises(SearXNGEngineError, match="search engines failed"):
            client.search(query="test query")
