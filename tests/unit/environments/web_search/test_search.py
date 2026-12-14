from strands_env.environments.web_search.tools.search import WebSearchToolkit

# ---------------------------------------------------------------------------
# _apply_blocked_domains
# ---------------------------------------------------------------------------


class TestApplyBlockedDomains:
    def test_appends_exclusions(self):
        result = WebSearchToolkit.apply_blocked_domains("python asyncio", ["example.com", "spam.org"])
        assert result == "python asyncio -site:example.com -site:spam.org"

    def test_empty_blocked_domains(self):
        result = WebSearchToolkit.apply_blocked_domains("python asyncio", [])
        assert result == "python asyncio"

    def test_no_blocked_domains(self):
        result = WebSearchToolkit.apply_blocked_domains("query", [])
        assert result == "query"


# ---------------------------------------------------------------------------
# format_results
# ---------------------------------------------------------------------------


class TestFormatResults:
    def test_formats_numbered_list(self):
        items = [
            {"title": "Result One", "link": "https://one.com", "snippet": "First snippet."},
            {"title": "Result Two", "link": "https://two.com", "snippet": "Second snippet."},
        ]
        result = WebSearchToolkit.format_results(items)
        assert "1. Result One (https://one.com):" in result
        assert "First snippet." in result
        assert "2. Result Two (https://two.com):" in result
        assert "Second snippet." in result

    def test_empty_results(self):
        result = WebSearchToolkit.format_results([])
        assert result == "No results found."

    def test_missing_fields_use_defaults(self):
        items = [{}]
        result = WebSearchToolkit.format_results(items)
        assert "No title available." in result
        assert "No URL available." in result
        assert "No snippet available." in result


# ---------------------------------------------------------------------------
# keenable_search
# ---------------------------------------------------------------------------


class _FakeResponse:
    def __init__(self, payload):
        self._payload = payload

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        return False

    def raise_for_status(self):
        pass

    async def json(self):
        return self._payload


class _FakeSession:
    def __init__(self, payload):
        self.payload = payload
        self.calls = []

    def post(self, url, json=None, headers=None):
        self.calls.append({"url": url, "json": json, "headers": headers})
        return _FakeResponse(self.payload)


KEENABLE_PAYLOAD = {
    "results": [
        {"title": "Asyncio docs", "url": "https://docs.python.org/3/library/asyncio.html", "snippet": "Asyncio intro."},
    ]
}


class TestKeenableSearch:
    async def test_request_and_formatting(self, monkeypatch):
        monkeypatch.setenv("KEENABLE_API_KEY", "k-test")
        toolkit = WebSearchToolkit(blocked_domains=["huggingface.co"], api_provider="keenable")
        session = _FakeSession(KEENABLE_PAYLOAD)
        monkeypatch.setattr(toolkit, "_get_session", lambda: session)

        result = await toolkit.search("python asyncio", top_k=50)

        call = session.calls[0]
        assert call["url"] == "https://api.keenable.ai/v1/search"
        assert call["headers"]["X-API-Key"] == "k-test"
        assert call["json"] == {"query": "python asyncio", "max_results": 10, "exclude_domains": ["huggingface.co"]}
        assert "1. Asyncio docs (https://docs.python.org/3/library/asyncio.html):" in result
        assert "Asyncio intro." in result

    async def test_missing_key_returns_error(self, monkeypatch):
        monkeypatch.delenv("KEENABLE_API_KEY", raising=False)
        toolkit = WebSearchToolkit(api_provider="keenable")
        result = await toolkit.search("anything")
        assert "KEENABLE_API_KEY" in result

    async def test_default_provider_is_still_serper(self, monkeypatch):
        monkeypatch.setenv("SERPER_API_KEY", "s-test")
        toolkit = WebSearchToolkit()
        session = _FakeSession({"organic": []})
        monkeypatch.setattr(toolkit, "_get_session", lambda: session)

        await toolkit.search("q")

        assert session.calls[0]["url"] == "https://google.serper.dev/search"
