from dataclasses import dataclass, field
from typing import Any


@dataclass
class SearchSession:
    query: str = ""
    results: list[dict[str, Any]] = field(default_factory=list)
    pageno: int = 1
    start_at: int = 0
    page_size: int = 10
    spans: list[tuple[int, int]] = field(default_factory=list)
    span_index: int = -1
    exhausted: bool = False
    pending_start: int | None = None

    @property
    def display_count(self) -> int:
        if self.page_size > 0:
            return self.page_size
        if 0 <= self.span_index < len(self.spans):
            start, end = self.spans[self.span_index]
            return end - start
        return 0

    def reset(self, query: str | None = None) -> None:
        if query is not None:
            self.query = query
        self.results.clear()
        self.pageno = 1
        self.start_at = 0
        self.spans.clear()
        self.span_index = -1
        self.exhausted = False
        self.pending_start = None

    def add_page(self, page_results: list[dict[str, Any]]) -> list[dict[str, Any]]:
        seen = {
            result.get("url") for result in self.results if isinstance(result.get("url"), str) and result.get("url")
        }
        new_results: list[dict[str, Any]] = []
        for result in page_results:
            url = result.get("url")
            key = url if isinstance(url, str) and url else None
            if key is None or key not in seen:
                new_results.append(result)
                if key:
                    seen.add(key)

        start = len(self.results)
        self.results.extend(new_results)
        self.pageno += 1

        if new_results:
            self.exhausted = False
        else:
            self.exhausted = True
            if self.page_size > 0 and self.start_at >= len(self.results):
                self.start_at = max(0, len(self.results) - self.page_size)

        if self.page_size == 0 and new_results:
            self.spans.append((start, len(self.results)))
            self.span_index = len(self.spans) - 1
            self.start_at = start

        if self.pending_start is not None:
            # Advance when cached results already cover the requested offset.
            if new_results or self.pending_start < len(self.results):
                self.start_at = self.pending_start
            self.pending_start = None

        return new_results

    def needs_more_results(self) -> bool:
        if self.pending_start is not None:
            return True
        return len(self.results) < self.start_at + self.page_size

    def next_page(self) -> str:
        if self.exhausted:
            return "end"
        if self.page_size == 0:
            if self.span_index + 1 < len(self.spans):
                self.span_index += 1
                start, end = self.spans[self.span_index]
                self.start_at = start
                return "render"
            return "fetch"
        target = self.start_at + self.page_size
        if len(self.results) >= target + self.page_size:
            self.start_at = target
            return "render"
        self.pending_start = target
        return "fetch"

    def previous_page(self) -> str:
        self.pending_start = None
        if self.page_size == 0:
            if self.span_index > 0:
                self.span_index -= 1
                start, end = self.spans[self.span_index]
                self.start_at = start
                self.exhausted = False
            return "render"
        self.start_at = max(0, self.start_at - self.page_size)
        self.exhausted = False
        return "render"

    def first_page(self) -> str:
        self.exhausted = False
        self.pending_start = None
        if self.page_size == 0:
            if self.spans:
                self.span_index = 0
                start, end = self.spans[0]
                self.start_at = start
            return "render"
        self.start_at = 0
        return "render"
