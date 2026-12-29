"""The optional limit on SerpApi searches per request to the agent."""

from __future__ import annotations

import logging
import threading
import time
from collections import OrderedDict

import httpx
import pytest

from serpapi_qwenpaw_plugin import limits, tools
from serpapi_qwenpaw_plugin.limits import LIMIT_ENV, SearchCounts, SearchLimit

KEY = "secret-key"
REQUEST = ("agent", "session")


def limit_of(maximum: int, counts: SearchCounts | None = None, *, started: bool = True):
    counts = counts or SearchCounts()
    if started:
        counts.start(REQUEST)
    return SearchLimit(counts, REQUEST, maximum)


def crawl_pages(request: dict) -> int:
    return request["params"]["max_pages"]


@pytest.mark.parametrize("value", [None, "", "   "])
def test_no_limit_is_set_by_default(monkeypatch, value) -> None:
    if value is None:
        monkeypatch.delenv(LIMIT_ENV, raising=False)
    else:
        monkeypatch.setenv(LIMIT_ENV, value)

    assert limits.read_limit() is None


@pytest.mark.parametrize(("value", "limit"), [("5", 5), (" 12\n", 12), ("1", 1)])
def test_the_limit_is_a_whole_number(monkeypatch, value, limit) -> None:
    monkeypatch.setenv(LIMIT_ENV, value)

    assert limits.read_limit() == limit


@pytest.mark.parametrize("value", ["0", "-1", "five", "5.5", "5 searches", "٥", "9" * 5000])
def test_a_mistyped_limit_is_an_error_not_no_limit(monkeypatch, value) -> None:
    monkeypatch.setenv(LIMIT_ENV, value)

    with pytest.raises(limits.LimitError, match=f"{LIMIT_ENV} must be a whole number"):
        limits.read_limit()


def test_searches_stop_at_the_limit(serpapi_requests) -> None:
    counts = SearchCounts()
    counts.start(REQUEST)

    results = [
        tools.search({"q": f"coffee {n}"}, api_key=KEY, limit=SearchLimit(counts, REQUEST, 2))
        for n in range(4)
    ]

    assert [result.is_error for result in results] == [False, False, True, True]
    assert len(serpapi_requests) == 2
    assert results[2].content == (
        "Error: Search limit reached. This request has used its limit of 2 SerpApi searches "
        f"({LIMIT_ENV}=2). Do not call SerpApi again for this request. Answer with the "
        "results you already have, and tell the user that the search limit was reached."
    )


def test_a_limit_of_one_reads_naturally(serpapi_requests) -> None:
    counts = SearchCounts()
    counts.start(REQUEST)
    tools.search({"q": "coffee"}, api_key=KEY, limit=SearchLimit(counts, REQUEST, 1))

    refused = tools.search({"q": "tea"}, api_key=KEY, limit=SearchLimit(counts, REQUEST, 1))

    assert "its limit of 1 SerpApi search (" in refused.content


def test_a_new_request_counts_from_zero(serpapi_requests) -> None:
    counts = SearchCounts()
    counts.start(REQUEST)
    tools.search({"q": "coffee"}, api_key=KEY, limit=SearchLimit(counts, REQUEST, 1))
    assert tools.search({"q": "tea"}, api_key=KEY, limit=SearchLimit(counts, REQUEST, 1)).is_error

    counts.start(REQUEST)

    assert not tools.search(
        {"q": "tea"}, api_key=KEY, limit=SearchLimit(counts, REQUEST, 1)
    ).is_error
    assert len(serpapi_requests) == 2


def test_each_request_has_its_own_count(serpapi_requests) -> None:
    counts = SearchCounts()
    other = ("agent", "another session")
    counts.start(REQUEST)
    counts.start(other)
    tools.search({"q": "coffee"}, api_key=KEY, limit=SearchLimit(counts, REQUEST, 1))

    assert not tools.search(
        {"q": "coffee"}, api_key=KEY, limit=SearchLimit(counts, other, 1)
    ).is_error
    assert tools.search({"q": "tea"}, api_key=KEY, limit=SearchLimit(counts, REQUEST, 1)).is_error


def test_every_search_sent_counts_even_when_serpapi_fails(serpapi_requests) -> None:
    # The count is of requests sent, whatever SerpApi answers or charges.
    serpapi_requests.responder = lambda url, kwargs: httpx.Response(500)
    limit = limit_of(1)

    failed = tools.search({"q": "coffee"}, api_key=KEY, limit=limit)
    refused = tools.search({"q": "coffee"}, api_key=KEY, limit=limit)

    assert failed.content == "Error: SerpApi upstream error (HTTP 500); try again shortly"
    assert "Search limit reached" in refused.content
    assert len(serpapi_requests) == 1


def test_calls_that_send_nothing_do_not_count(serpapi_requests) -> None:
    limit = limit_of(1)

    assert tools.search({"q": "coffee"}, "brief", api_key=KEY, limit=limit).is_error
    assert tools.search({"engine": "google_flights"}, api_key=KEY, limit=limit).is_error
    missing_key = tools.search({"q": "coffee"}, api_key="", limit=limit)
    assert "SERPAPI_API_KEY is not set" in missing_key.content
    assert not serpapi_requests

    assert not tools.search({"q": "coffee"}, api_key=KEY, limit=limit).is_error
    assert len(serpapi_requests) == 1


def test_reading_and_mapping_a_page_count_as_one_search(serpapi_requests) -> None:
    limit = limit_of(2)

    assert not tools.extract({"url": "https://example.com"}, api_key=KEY, limit=limit).is_error
    assert not tools.extract(
        {"url": "https://example.com", "mode": "map"}, api_key=KEY, limit=limit
    ).is_error
    assert tools.extract({"url": "https://example.com"}, api_key=KEY, limit=limit).is_error
    assert len(serpapi_requests) == 2
    assert "max_pages" not in serpapi_requests[0]["params"]
    assert "max_pages" not in serpapi_requests[1]["params"]


def test_a_crawl_is_lowered_to_the_searches_left(serpapi_requests) -> None:
    limit = limit_of(5)
    tools.search({"q": "coffee"}, api_key=KEY, limit=limit)
    tools.search({"q": "tea"}, api_key=KEY, limit=limit)

    crawl = tools.extract(
        {"url": "https://example.com", "mode": "crawl", "max_pages": 20},
        api_key=KEY,
        limit=limit,
    )

    assert not crawl.is_error
    assert crawl_pages(serpapi_requests[-1]) == 3
    assert limit.note == (
        "Note: this crawl was limited to 3 pages, because the request had 3 of its "
        f"5 SerpApi searches left ({LIMIT_ENV}=5)."
    )
    # The crawl used everything that was left.
    assert tools.search({"q": "milk"}, api_key=KEY, limit=limit).is_error
    assert len(serpapi_requests) == 3


def test_a_crawl_without_max_pages_counts_as_serpapis_default(serpapi_requests) -> None:
    roomy = limit_of(25)
    tools.extract({"url": "https://example.com", "mode": "crawl"}, api_key=KEY, limit=roomy)

    assert crawl_pages(serpapi_requests[-1]) == 10
    assert roomy.note is None
    assert roomy.counts.take(REQUEST, 100, 25) == (15, 15)

    tight = limit_of(4)
    tools.extract({"url": "https://example.com", "mode": "crawl"}, api_key=KEY, limit=tight)

    assert crawl_pages(serpapi_requests[-1]) == 4
    assert "limited to 4 pages" in tight.note


def test_a_crawl_within_the_limit_is_sent_as_asked(serpapi_requests) -> None:
    limit = limit_of(10)

    tools.extract(
        {"url": "https://example.com", "mode": "crawl", "max_pages": "3"},
        api_key=KEY,
        limit=limit,
    )

    assert crawl_pages(serpapi_requests[-1]) == 3
    assert limit.note is None
    assert limit.counts.take(REQUEST, 100, 10) == (7, 7)


def test_a_crawl_sent_through_the_search_tool_is_counted_by_page(serpapi_requests) -> None:
    limit = limit_of(2)

    tools.search(
        {"engine": "extract", "url": "https://example.com", "mode": "crawl", "max_pages": 50},
        api_key=KEY,
        limit=limit,
    )

    assert crawl_pages(serpapi_requests[-1]) == 2
    assert tools.search({"q": "coffee"}, api_key=KEY, limit=limit).is_error


@pytest.mark.parametrize("pages", [0, -3, "many", 2.5, True, [5], "9" * 5000])
def test_a_crawl_needs_a_page_count_the_limit_can_use(serpapi_requests, pages) -> None:
    limit = limit_of(5)

    result = tools.extract(
        {"url": "https://example.com", "mode": "crawl", "max_pages": pages},
        api_key=KEY,
        limit=limit,
    )

    assert result.content == "Error: max_pages must be a whole number of 1 or more."
    assert not serpapi_requests
    assert limit.counts.take(REQUEST, 5, 5) == (5, 5)


def test_without_a_limit_a_crawl_is_sent_unchanged(serpapi_requests) -> None:
    tools.extract({"url": "https://example.com", "mode": "crawl"}, api_key=KEY)
    tools.extract({"url": "https://example.com", "mode": "crawl", "max_pages": "many"}, api_key=KEY)

    assert "max_pages" not in serpapi_requests[0]["params"]
    assert serpapi_requests[1]["params"]["max_pages"] == "many"


def test_a_call_outside_a_known_request_is_limited_on_its_own(serpapi_requests) -> None:
    # If QwenPaw runs a tool without announcing a request, nothing would ever
    # reset a count, so the limit covers each call by itself.
    counts = SearchCounts()

    for _ in range(3):
        assert not tools.search(
            {"q": "coffee"}, api_key=KEY, limit=SearchLimit(counts, REQUEST, 1)
        ).is_error
    tools.extract(
        {"url": "https://example.com", "mode": "crawl", "max_pages": 40},
        api_key=KEY,
        limit=SearchLimit(counts, REQUEST, 6),
    )

    assert len(serpapi_requests) == 4
    assert crawl_pages(serpapi_requests[-1]) == 6


def test_searches_running_at_the_same_time_cannot_pass_the_limit() -> None:
    class Slow(OrderedDict):
        def get(self, key, default=None):
            value = super().get(key, default)
            time.sleep(0.002)  # let another call run between reading and writing the count
            return value

    counts = SearchCounts()
    counts.start(REQUEST)
    counts._used = Slow(counts._used)
    granted: list[int] = []
    ready = threading.Barrier(20)

    def take() -> None:
        ready.wait()
        granted.append(counts.take(REQUEST, 1, 7)[0])

    threads = [threading.Thread(target=take) for _ in range(20)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert sum(granted) == 7


def test_only_the_most_recent_requests_are_remembered(monkeypatch) -> None:
    monkeypatch.setattr(limits, "MAX_TRACKED_REQUESTS", 3)
    counts = SearchCounts()

    for session in range(5):
        counts.start(("agent", session))
        counts.take(("agent", session), 1, 1)

    # The newest requests keep their counts; the oldest are limited call by call.
    assert counts.take(("agent", 4), 1, 1) == (0, 0)
    assert counts.take(("agent", 0), 1, 1) == (1, 1)


def test_a_request_that_is_still_searching_is_not_forgotten(monkeypatch) -> None:
    monkeypatch.setattr(limits, "MAX_TRACKED_REQUESTS", 2)
    counts = SearchCounts()
    counts.start("first")
    counts.start("second")
    counts.take("first", 1, 1)

    counts.start("third")

    # "second" was the one left idle, so it made room. "first" keeps its count.
    assert counts.take("first", 1, 1) == (0, 0)


def test_a_call_outside_a_known_request_is_logged(caplog) -> None:
    counts = SearchCounts()
    counts.start(REQUEST)

    with caplog.at_level(logging.WARNING, logger=limits.__name__):
        counts.take(REQUEST, 1, 5)
        assert not caplog.records
        counts.take("never started", 1, 5)

    assert [LIMIT_ENV in record.getMessage() for record in caplog.records] == [True]


@pytest.mark.parametrize("engine", ["Extract", " extract ", "EXTRACT"])
def test_a_crawl_is_counted_by_page_however_the_engine_is_written(
    serpapi_requests, engine
) -> None:
    limit = limit_of(2)

    tools.search(
        {"engine": engine, "url": "https://example.com", "mode": "crawl", "max_pages": 100},
        api_key=KEY,
        limit=limit,
    )

    assert crawl_pages(serpapi_requests[-1]) == 2
    assert tools.search({"q": "coffee"}, api_key=KEY, limit=limit).is_error


@pytest.mark.parametrize("engine", [["extract"], ["google", "extract"], {"name": "extract"}, 7])
def test_an_engine_that_is_not_one_name_is_refused_under_a_limit(serpapi_requests, engine) -> None:
    # httpx would send a list as engine=extract, and the crawl would go out uncounted.
    limit = limit_of(2)

    result = tools.search(
        {"engine": engine, "url": "https://example.com", "mode": "crawl", "max_pages": 100},
        api_key=KEY,
        limit=limit,
    )

    assert result.content == "Error: engine must be the name of one SerpApi engine."
    assert not serpapi_requests
    assert limit.counts.take(REQUEST, 2, 2) == (2, 2)


@pytest.mark.parametrize("mode", ["Crawl", " crawl ", "CRAWL"])
def test_a_crawl_is_counted_by_page_however_the_mode_is_written(serpapi_requests, mode) -> None:
    limit = limit_of(3)

    tools.extract(
        {"url": "https://example.com", "mode": mode, "max_pages": 50}, api_key=KEY, limit=limit
    )

    assert crawl_pages(serpapi_requests[-1]) == 3


@pytest.mark.parametrize(
    ("pages", "sent"), [("", 4), (None, 4), (3.0, 3), (" 2 ", 2), ("3", 3), (9.0, 4)]
)
def test_page_counts_a_model_may_send(serpapi_requests, pages, sent) -> None:
    limit = limit_of(4)

    result = tools.extract(
        {"url": "https://example.com", "mode": "crawl", "max_pages": pages},
        api_key=KEY,
        limit=limit,
    )

    assert not result.is_error
    assert crawl_pages(serpapi_requests[-1]) == sent
