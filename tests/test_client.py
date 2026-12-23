from __future__ import annotations

import logging
from typing import Any

import httpx
import pytest

from serpapi_qwenpaw_plugin import client


def test_call_serpapi_defaults_to_markdown(serpapi_requests) -> None:
    serpapi_requests.responder = lambda url, kwargs: httpx.Response(
        200,
        text="---\nsearch: coffee\nkey: test-key\n---\n\n## Results\n",
        headers={"content-type": "text/markdown; charset=utf-8"},
    )

    result = client.call_serpapi("google_light", {"q": "coffee"}, api_key="test-key")

    assert result == "---\nsearch: coffee\nkey: [redacted]\n---\n\n## Results"
    captured = serpapi_requests[-1]
    assert captured["url"] == "https://serpapi.com/search"
    assert captured["params"] == {
        "q": "coffee",
        "engine": "google_light",
        "api_key": "test-key",
        "output": "md",
    }
    assert captured["headers"]["Accept"] == "text/markdown"
    assert captured["timeout"] == 90.0


def test_call_serpapi_allows_json_override(serpapi_requests) -> None:
    serpapi_requests.responder = lambda url, kwargs: httpx.Response(
        200,
        json={"organic_results": [], "debug_url": "https://example.com/?key=test-key"},
    )

    result = client.call_serpapi(
        "google_light", {"q": "coffee", "output": "json"}, api_key="test-key"
    )

    assert result == {
        "organic_results": [],
        "debug_url": "https://example.com/?key=[redacted]",
    }
    assert serpapi_requests[-1]["params"]["output"] == "json"
    assert serpapi_requests[-1]["headers"]["Accept"] == "application/json"


def test_extract_uses_the_extract_timeout(serpapi_requests) -> None:
    serpapi_requests.responder = lambda url, kwargs: httpx.Response(
        200, json={"markdown": "# Page"}
    )

    client.call_serpapi("extract", {"url": "https://example.com", "output": "json"}, api_key="k")

    assert serpapi_requests[-1]["timeout"] == client.EXTRACT_TIMEOUT_SECONDS == 90.0


def test_caller_params_cannot_replace_the_key_or_engine(serpapi_requests) -> None:
    client.call_serpapi(
        "google",
        {"q": "coffee", "api_key": "other", "engine": "bing", "output": "json", "gl": ""},
        api_key="test-key",
    )

    params = serpapi_requests[-1]["params"]
    assert params["api_key"] == "test-key"
    assert params["engine"] == "google"
    assert "gl" not in params


def test_missing_key_sends_no_request(serpapi_requests) -> None:
    with pytest.raises(client.SerpApiError, match="SERPAPI_API_KEY is not set"):
        client.call_serpapi("google_light", {"q": "coffee"}, api_key="")

    assert not serpapi_requests


def test_markdown_api_error_is_safe(serpapi_requests) -> None:
    serpapi_requests.responder = lambda url, kwargs: httpx.Response(
        200, json={"error": "Invalid secret-key"}
    )

    with pytest.raises(client.SerpApiError, match=r"Invalid \[redacted\]"):
        client.call_serpapi("google_light", {"q": "coffee"}, api_key="secret-key")


def test_http_400_returns_safe_api_error(serpapi_requests) -> None:
    serpapi_requests.responder = lambda url, kwargs: httpx.Response(
        400, json={"error": "Invalid children_ages for secret-key"}
    )

    with pytest.raises(client.SerpApiError, match=r"Invalid children_ages for \[redacted\]"):
        client.call_serpapi(
            "google_hotels", {"q": "Bali", "output": "md"}, api_key="secret-key"
        )


def test_http_400_without_json_uses_generic_error(serpapi_requests) -> None:
    serpapi_requests.responder = lambda url, kwargs: httpx.Response(400, text="Bad request")

    with pytest.raises(client.SerpApiError, match=r"request failed \(HTTP 400\)"):
        client.call_serpapi(
            "google_hotels", {"q": "Bali", "output": "md"}, api_key="secret-key"
        )


@pytest.mark.parametrize(
    "status, message",
    [
        (401, "SerpApi rejected the API key"),
        (429, "SerpApi quota exhausted; try again later"),
        (503, "SerpApi upstream error (HTTP 503); try again shortly"),
    ],
)
def test_http_status_errors(serpapi_requests, status: int, message: str) -> None:
    serpapi_requests.responder = lambda url, kwargs: httpx.Response(
        status, json={"error": "Your key secret-key is invalid"}
    )

    with pytest.raises(client.SerpApiError) as error:
        client.call_serpapi("google_light", {"q": "coffee"}, api_key="secret-key")

    assert str(error.value) == message


def test_network_errors_never_include_the_request_url(monkeypatch) -> None:
    def fail(url: str, **kwargs: Any) -> httpx.Response:
        raise httpx.ConnectError(f"failed {url}?api_key={kwargs['params']['api_key']}")

    monkeypatch.setattr(httpx, "get", fail)

    with pytest.raises(client.SerpApiError) as error:
        client.call_serpapi("google_light", {"q": "coffee"}, api_key="secret-key")

    assert str(error.value) == "Could not reach SerpApi; try again shortly"
    assert error.value.__cause__ is None


def test_request_log_never_includes_the_key(monkeypatch, caplog) -> None:
    # httpx logs every request URL at INFO, and the key travels in the query string.
    # Only the transport is replaced, so httpx's own logging still runs.
    monkeypatch.setattr(
        httpx.HTTPTransport,
        "handle_request",
        lambda self, request: httpx.Response(200, json={"organic_results": []}),
    )

    with caplog.at_level(logging.INFO, logger="httpx"):
        client.call_serpapi(
            "google_light", {"q": "coffee", "output": "json"}, api_key="secret-key"
        )

    lines = [record.getMessage() for record in caplog.records if record.name == "httpx"]
    assert lines, "httpx logged no request line; the test no longer covers the leak"
    assert all("secret-key" not in line for line in lines)
    assert "api_key=[redacted]" in lines[0]
    # The filter is scoped to the request and leaves the shared logger as it was.
    assert not any(
        isinstance(item, client._RedactApiKey) for item in logging.getLogger("httpx").filters
    )


def test_http_200_markdown_error_is_bounded_and_redacted(serpapi_requests) -> None:
    message = "No results for secret-key " + "x" * 600
    body = "---\nsearch_metadata:\n  status: Success\n---\n\n## Error\n\n" + message
    body += "\n\n## Pagination\n\nUnrelated next section"
    body = "\ufeff" + body.replace("\n", "\r\n")
    serpapi_requests.responder = lambda url, kwargs: httpx.Response(
        200, text=body, headers={"content-type": "text/markdown"}
    )

    with pytest.raises(client.SerpApiError) as error:
        client.call_serpapi("google_news_light", {"q": "no results"}, api_key="secret-key")

    assert str(error.value) == message.replace("secret-key", "[redacted]")[:500]


@pytest.mark.parametrize(
    "engine, body",
    [
        ("extract", "---\ntitle: Error handling\n---\n\n## Error\n\nAn article about errors."),
        (
            "google_news_light",
            "---\nengine: google_news_light\n---\n\n"
            "## News Results\n\n| Title |\n| --- |\n| Error |\n\n```\n## Error\n```",
        ),
    ],
)
def test_markdown_content_is_not_mistaken_for_an_api_error(
    serpapi_requests, engine: str, body: str
) -> None:
    serpapi_requests.responder = lambda url, kwargs: httpx.Response(
        200, text=body, headers={"content-type": "text/markdown"}
    )

    assert client.call_serpapi(engine, {"output": "md"}, api_key="secret-key") == body
