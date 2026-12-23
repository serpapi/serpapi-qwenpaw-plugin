"""Real SerpApi requests through the search and extract tools.

Run with: SERPAPI_API_KEY=your_private_api_key uv run pytest -m live
The suite uses about 14 search credits. Live crawls are capped at two pages.
"""

from __future__ import annotations

import json
import os
from datetime import date, timedelta
from urllib.parse import urlparse

import pytest

from serpapi_qwenpaw_plugin import tools

pytestmark = pytest.mark.live

BOOKS = "https://books.toscrape.com/catalogue/category/books/travel_2/index.html"
BOOK = "https://books.toscrape.com/catalogue/a-light-in-the-attic_1000/index.html"


@pytest.fixture(scope="module")
def api_key() -> str:
    key = os.getenv("SERPAPI_API_KEY", "").strip()
    if not key:
        pytest.skip("SERPAPI_API_KEY is required for live tests")
    return key


def _json(result: tools.TextResult) -> dict:
    assert not result.is_error, result.content
    return json.loads(result.content)


def _assert_markdown(result: tools.TextResult) -> None:
    assert not result.is_error, result.content
    assert result.content.startswith("---\n")
    assert "\n---\n" in result.content


def _assert_http_url(value: object) -> None:
    parsed = urlparse(str(value))
    assert parsed.scheme in {"http", "https"}
    assert parsed.netloc


def test_live_default_search_returns_google_light_json(api_key: str) -> None:
    data = _json(tools.search({"q": "python programming language"}, api_key=api_key))

    assert data["search_parameters"]["engine"] == "google_light"
    assert data["organic_results"]
    for result in data["organic_results"]:
        _assert_http_url(result["link"])


def test_live_compact_search_removes_metadata(api_key: str) -> None:
    data = _json(
        tools.search({"q": "coffee", "engine": "google"}, "compact", api_key=api_key)
    )

    assert data["organic_results"]
    for field in tools.COMPACT_REMOVED_FIELDS:
        assert field not in data


def test_live_markdown_search(api_key: str) -> None:
    result = tools.search({"q": "coffee", "output": "md"}, api_key=api_key)

    _assert_markdown(result)
    assert api_key not in result.content


@pytest.mark.parametrize(
    "params, field",
    [
        ({"engine": "google_news", "q": "reusable rockets"}, "news_results"),
        ({"engine": "baidu", "q": "咖啡"}, "organic_results"),
        ({"engine": "amazon", "k": "usb c cable"}, "organic_results"),
        ({"engine": "youtube", "search_query": "python asyncio tutorial"}, "video_results"),
    ],
)
def test_live_other_engines(api_key: str, params: dict, field: str) -> None:
    data = _json(tools.search(params, api_key=api_key))

    assert data[field]


def test_live_flights_with_required_parameters(api_key: str) -> None:
    outbound = date.today() + timedelta(days=30)
    data = _json(
        tools.search(
            {
                "engine": "google_flights",
                "departure_id": "JFK",
                "arrival_id": "LAX",
                "outbound_date": outbound.isoformat(),
                "return_date": (outbound + timedelta(days=7)).isoformat(),
            },
            "compact",
            api_key=api_key,
        )
    )

    assert data.get("best_flights") or data.get("other_flights")


@pytest.mark.parametrize("output", ["md", "json"])
def test_live_empty_search_returns_an_error(api_key: str, output: str) -> None:
    result = tools.search(
        {
            "engine": "google_news",
            "q": '"qwenpaw-serpapi-no-results-20261210-zxqv-746291"',
            "output": output,
        },
        api_key=api_key,
    )

    assert result.is_error
    assert "hasn't returned any results" in result.content


def test_live_rejected_key(api_key: str) -> None:
    del api_key  # Skip with the rest of the suite when no key is set.
    result = tools.search({"q": "coffee"}, api_key="not-a-real-serpapi-key")

    assert result == tools.TextResult("Error: SerpApi rejected the API key", is_error=True)


def test_live_extract_scrape_compact_markdown(api_key: str) -> None:
    result = tools.extract(
        {"url": BOOK, "include_tags": ".product_main", "exclude_tags": "form"},
        "compact",
        api_key=api_key,
    )

    assert not result.is_error, result.content
    assert "A Light in the Attic" in result.content
    assert "£51.77" in result.content


def test_live_extract_map_returns_urls(api_key: str) -> None:
    data = _json(
        tools.extract(
            {"url": BOOKS, "mode": "map", "include_sitemap": False}, api_key=api_key
        )
    )

    assert data["urls"]
    for entry in data["urls"]:
        _assert_http_url(entry["url"])


def test_live_extract_crawl_is_capped(api_key: str) -> None:
    data = _json(
        tools.extract(
            {"url": BOOKS, "mode": "crawl", "max_pages": 2, "max_depth": 1, "output": "json"},
            "compact",
            api_key=api_key,
        )
    )

    assert len(data["pages"]) == 2
    assert any(page.get("markdown", "").strip() for page in data["pages"])
