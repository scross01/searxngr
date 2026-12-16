from searxngr.session import SearchSession


def result_page(prefix: str, count: int) -> list[dict[str, str]]:
    return [{"url": f"https://example.com/{prefix}-{index}"} for index in range(count)]


def test_positive_navigation_does_not_advance_server_cursor():
    session = SearchSession(query="test", page_size=10, results=result_page("a", 10), pageno=2)

    assert session.next_page() == "fetch"
    assert session.start_at == 0
    assert session.pageno == 2

    session.add_page(result_page("b", 10))
    assert session.pageno == 3
    assert session.start_at == 10
    assert session.display_count == 10


def test_empty_or_duplicate_fetch_restores_positive_window():
    for empty_page in ([], result_page("a", 10)):
        session = SearchSession(query="test", page_size=10, results=result_page("a", 10), pageno=2)

        assert session.next_page() == "fetch"
        assert session.start_at == 0
        assert session.add_page(empty_page) == []

        assert session.exhausted is True
        assert session.start_at == 0
        assert session.results[session.start_at : session.start_at + session.display_count] == result_page("a", 10)
        assert session.next_page() == "end"
        assert session.start_at == 0

        session.previous_page()
        assert session.exhausted is False


def test_empty_final_fetch_advances_to_cached_remainder():
    """A partial final server page must stay reachable when the next fetch is empty."""
    session = SearchSession(query="test", page_size=10, results=result_page("a", 12), pageno=2)

    assert session.next_page() == "fetch"
    assert session.add_page([]) == []

    assert session.exhausted is True
    assert session.start_at == 10
    rendered = session.results[session.start_at : session.start_at + session.display_count]
    assert rendered == result_page("a", 12)[10:]


def test_duplicate_only_final_fetch_advances_to_cached_remainder():
    """A duplicate-only response is as final as an empty one for pagination."""
    session = SearchSession(query="test", page_size=10, results=result_page("a", 12), pageno=2)

    assert session.next_page() == "fetch"
    assert session.add_page(result_page("a", 10)) == []

    assert session.exhausted is True
    assert session.start_at == 10
    rendered = session.results[session.start_at : session.start_at + session.display_count]
    assert rendered == result_page("a", 12)[10:]


def test_zero_count_empty_fetch_marks_exhaustion_without_advancing_span():
    session = SearchSession(query="test", page_size=0)
    session.add_page(result_page("a", 3))

    assert session.next_page() == "fetch"
    assert session.add_page([]) == []

    assert session.exhausted is True
    assert session.spans == [(0, 3)]
    assert session.span_index == 0
    assert session.start_at == 0
    assert session.next_page() == "end"


def test_zero_count_spans_support_retained_navigation():
    session = SearchSession(query="test", page_size=0)

    session.add_page(result_page("a", 3))
    assert session.pageno == 2
    assert session.start_at == 0
    assert session.display_count == 3
    assert session.next_page() == "fetch"

    session.add_page(result_page("b", 2))
    assert session.spans == [(0, 3), (3, 5)]
    assert session.span_index == 1
    assert session.start_at == 3
    assert session.display_count == 2

    session.previous_page()
    assert session.span_index == 0
    assert session.start_at == 0
    assert session.display_count == 3

    assert session.next_page() == "render"
    assert session.span_index == 1
    assert session.start_at == 3
    assert session.display_count == 2

    session.first_page()
    assert session.span_index == 0
    assert session.start_at == 0
    assert session.display_count == 3


def test_reset_clears_results_cursor_and_spans():
    session = SearchSession(query="old", page_size=0, results=result_page("a", 3), pageno=4)
    session.spans.append((0, 3))
    session.span_index = 0
    session.start_at = 3

    session.reset("new")

    assert session.query == "new"
    assert session.results == []
    assert session.pageno == 1
    assert session.start_at == 0
    assert session.spans == []
    assert session.span_index == -1


def test_add_page_tolerates_non_string_url():
    session = SearchSession(query="q", page_size=10)
    assert session.add_page([{"url": ["https://x"]}, {"url": "https://ok"}]) == [
        {"url": ["https://x"]},
        {"url": "https://ok"},
    ]


def test_failed_fetch_then_retry_does_not_skip_a_page():
    session = SearchSession(query="test", page_size=10, results=result_page("a", 10), pageno=2)

    assert session.next_page() == "fetch"
    # The fetch failed: nothing was added, pageno did not advance.
    assert session.next_page() == "fetch"
    session.add_page(result_page("b", 10))

    assert session.pageno == 3
    assert session.start_at == 10
    rendered = session.results[session.start_at : session.start_at + session.display_count]
    assert rendered == result_page("b", 10)
