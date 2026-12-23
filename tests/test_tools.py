from __future__ import annotations

import json

import httpx
import pytest

from serpapi_qwenpaw_plugin import tools

KEY = "secret-key"


def test_search_defaults_to_google_light_json(serpapi_requests) -> None:
    result = tools.search({"q": "coffee"}, api_key=KEY)

    assert not result.is_error
    assert json.loads(result.content) == {"organic_results": []}
    params = serpapi_requests[-1]["params"]
    assert params["engine"] == "google_light"
    assert params["output"] == "json"
    assert params["q"] == "coffee"


def test_search_passes_every_engine_parameter_through(serpapi_requests) -> None:
    tools.search(
        {
            "engine": "amazon",
            "k": "headphones",
            "amazon_domain": "amazon.co.uk",
            "page": 2,
            "no_cache": True,
        },
        api_key=KEY,
    )

    params = serpapi_requests[-1]["params"]
    assert params["engine"] == "amazon"
    assert params["k"] == "headphones"
    assert params["amazon_domain"] == "amazon.co.uk"
    assert params["page"] == 2
    assert params["no_cache"] is True


def test_compact_mode_removes_metadata(serpapi_requests) -> None:
    serpapi_requests.responder = lambda url, kwargs: httpx.Response(
        200,
        json={
            "search_metadata": {"id": "1"},
            "search_parameters": {"q": "coffee"},
            "search_information": {},
            "pagination": {},
            "serpapi_pagination": {},
            "organic_results": [{"title": "Coffee"}],
        },
    )

    complete = json.loads(tools.search({"q": "coffee"}, api_key=KEY).content)
    compact = json.loads(tools.search({"q": "coffee"}, "compact", api_key=KEY).content)

    assert "search_metadata" in complete
    assert compact == {"organic_results": [{"title": "Coffee"}]}


def test_markdown_is_returned_unchanged(serpapi_requests) -> None:
    body = "---\nengine: google_light\n---\n\n## Organic Results\n\n1. Coffee"
    serpapi_requests.responder = lambda url, kwargs: httpx.Response(
        200, text=body, headers={"content-type": "text/markdown"}
    )

    result = tools.search({"q": "coffee", "output": "md"}, "compact", api_key=KEY)

    assert result == tools.TextResult(body)
    assert serpapi_requests[-1]["headers"]["Accept"] == "text/markdown"


def test_invalid_mode_and_output_match_the_mcp_errors(serpapi_requests) -> None:
    assert tools.search({"q": "coffee"}, "full", api_key=KEY) == tools.TextResult(
        "Error: Invalid mode. Must be 'complete' or 'compact'", is_error=True
    )
    assert tools.search({"q": "coffee", "output": "html"}, api_key=KEY) == tools.TextResult(
        "Error: Invalid output. Use either 'md' or 'json' for the output parameter.",
        is_error=True,
    )
    assert not serpapi_requests


def test_missing_engine_parameters_are_named_before_any_request(serpapi_requests) -> None:
    result = tools.search(
        {"engine": "google_flights", "departure_id": "JFK"}, api_key=KEY
    )

    assert result.is_error
    assert result.content == (
        "Error: Missing Google Flights parameters: arrival_id, outbound_date, return_date. "
        "Ask for these values and retry. "
        'See serpapi_engines with {"engine": "google_flights"}.'
    )
    assert not serpapi_requests


def test_search_without_a_query_names_q(serpapi_requests) -> None:
    result = tools.search(None, api_key=KEY)

    assert result.is_error
    assert result.content.startswith("Error: Missing Google Light parameters: q.")
    assert not serpapi_requests


def test_invalid_engine_parameters_are_reported(serpapi_requests) -> None:
    result = tools.search(
        {
            "engine": "google_hotels",
            "q": "Kyoto",
            "check_in_date": "2027-03-10",
            "check_out_date": "2027-03-09",
        },
        api_key=KEY,
    )

    assert result == tools.TextResult(
        "Error: check_out_date must be after check_in_date.", is_error=True
    )
    assert not serpapi_requests


def test_alternative_parameters_satisfy_a_requirement(serpapi_requests) -> None:
    result = tools.search({"engine": "amazon", "node": "172282"}, api_key=KEY)

    assert not result.is_error
    assert serpapi_requests[-1]["params"]["node"] == "172282"


@pytest.mark.parametrize(
    "params",
    [
        {"engine": "youtube", "sp": "EgIQAQ%3D%3D"},
        {"engine": "google_trends", "data_type": "RELATED_QUERIES", "cat": "71"},
        {"engine": "google_trends", "cat": 71},
        {
            "engine": "google_maps",
            "data": "!4m5!3m4!1s0x89c259af336b3341:0xa4969e07ce3108de!8m2!3d40.7!4d-73.9",
        },
        {
            "engine": "google_scholar_author",
            "view_op": "view_citation",
            "citation_id": "LSsXyncAAAAJ:9yKSN-GCB0IC",
        },
        {"engine": "google_images", "tbs": "rimg:CabcDEF"},
        {"engine": "google", "udm": "2", "tbs": "rimg:CabcDEF"},
        {"engine": "google_shopping_light", "shoprs": "CAEYAyoG"},
    ],
)
def test_follow_up_searches_without_a_query_are_sent(serpapi_requests, params) -> None:
    # Each uses a token or filter from an earlier result in place of a query,
    # as serpapi-mcp 2.4.0 allows.
    result = tools.search(params, api_key=KEY)

    assert not result.is_error, result.content
    assert len(serpapi_requests) == 1


def test_a_search_with_no_query_or_token_is_still_blocked(serpapi_requests) -> None:
    result = tools.search({"engine": "youtube"}, api_key=KEY)

    assert result.is_error
    assert "search_query" in result.content
    assert not serpapi_requests


def test_unknown_engines_are_left_to_serpapi(serpapi_requests) -> None:
    serpapi_requests.responder = lambda url, kwargs: httpx.Response(
        400, json={"error": "Unsupported `altavista` search engine."}
    )

    result = tools.search({"engine": "altavista", "q": "coffee"}, api_key=KEY)

    assert result == tools.TextResult(
        "Error: Unsupported `altavista` search engine.", is_error=True
    )


def test_missing_key_is_reported_after_parameter_checks(serpapi_requests) -> None:
    result = tools.search({"q": "coffee"}, api_key="")

    assert result.is_error
    assert result.content.startswith("Error: SERPAPI_API_KEY is not set.")
    assert "https://serpapi.com/manage-api-key" in result.content
    assert not serpapi_requests


def test_unexpected_failures_are_tool_errors_without_the_key(monkeypatch) -> None:
    def fail(url, **kwargs):
        raise TypeError(f"cannot encode {kwargs['params']['api_key']}")

    monkeypatch.setattr(httpx, "get", fail)

    result = tools.search({"q": "coffee"}, api_key=KEY)

    assert result == tools.TextResult("Error: cannot encode [redacted]", is_error=True)


def test_extract_compact_defaults_to_markdown(serpapi_requests) -> None:
    serpapi_requests.responder = lambda url, kwargs: httpx.Response(
        200, text="---\ntitle: Example\n---\n\n# Example", headers={"content-type": "text/markdown"}
    )

    result = tools.extract({"url": "https://example.com"}, "compact", api_key=KEY)

    assert result.content == "---\ntitle: Example\n---\n\n# Example"
    params = serpapi_requests[-1]["params"]
    assert params["engine"] == "extract"
    assert params["output"] == "md"
    assert serpapi_requests[-1]["timeout"] == 90.0


def test_extract_compact_json_keeps_markdown_and_error(serpapi_requests) -> None:
    serpapi_requests.responder = lambda url, kwargs: httpx.Response(
        200,
        json={
            "search_metadata": {"id": "1"},
            "page_information": {"title": "Example"},
            "markdown": "# Example",
        },
    )

    result = tools.extract(
        {"url": "https://example.com", "output": "json"}, "compact", api_key=KEY
    )

    assert json.loads(result.content) == {"markdown": "# Example"}


def test_extract_complete_returns_full_json(serpapi_requests) -> None:
    payload = {"search_metadata": {"id": "1"}, "urls": [{"url": "https://example.com/a"}]}
    serpapi_requests.responder = lambda url, kwargs: httpx.Response(200, json=payload)

    result = tools.extract({"url": "https://example.com", "mode": "map"}, api_key=KEY)

    assert json.loads(result.content) == payload
    params = serpapi_requests[-1]["params"]
    assert params["mode"] == "map"
    assert params["output"] == "json"


def test_extract_requires_a_url(serpapi_requests) -> None:
    result = tools.extract({}, api_key=KEY)

    assert result.is_error
    assert result.content.startswith("Error: Missing Extract parameters: url.")
    assert not serpapi_requests


def test_extract_ignores_a_different_engine(serpapi_requests) -> None:
    tools.extract({"url": "https://example.com", "engine": "google"}, api_key=KEY)

    assert serpapi_requests[-1]["params"]["engine"] == "extract"


def test_engines_index_lists_the_catalog() -> None:
    result = tools.engines()

    index = json.loads(result.content)
    assert not result.is_error
    assert index["count"] == len(index["engines"]) >= 100
    assert {"google", "google_light", "extract", "amazon"} <= set(index["engines"])


def test_engine_schema_hides_the_api_key_parameter() -> None:
    result = tools.engines("google_news")

    schema = json.loads(result.content)
    assert schema["engine"] == "google_news"
    assert "q" in schema["params"]
    assert "api_key" not in schema["common_params"]
    assert schema["common_params"]["output"]["options"] == ["json", "md"]
    assert "\n" not in result.content


@pytest.mark.parametrize(
    "engine, message",
    [
        ("../client", "Error: Invalid engine name: '../client'. Expected [a-z0-9_]+."),
        (
            "altavista",
            "Error: Unknown engine: 'altavista'. "
            "Call serpapi_engines without an engine for the full list.",
        ),
    ],
)
def test_engine_lookup_errors(engine: str, message: str) -> None:
    assert tools.engines(engine) == tools.TextResult(message, is_error=True)
