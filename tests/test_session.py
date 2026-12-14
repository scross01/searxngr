from searxngr.session import SearchSession


def result_page(prefix: str, count: int) -> list[dict[str, str]]:
    return [{"url": f"https://example.com/{prefix}-{index}"} for index in range(count)]


def test_positive_navigation_does_not_advance_server_cursor():
    session = SearchSession(query="test", page_size=10, results=result_page("a", 10), pageno=2)

    assert session.next_page() == "fetch"
    assert session.start_at == 10
    assert session.pageno == 2

    session.add_page(result_page("b", 10))
    assert session.pageno == 3
    assert session.start_at == 10
    assert session.display_count == 10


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
