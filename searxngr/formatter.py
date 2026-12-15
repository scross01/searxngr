import os
import textwrap
from typing import Any
from urllib.parse import urlparse

from babel.dates import format_date
from dateutil.parser import parse
from html2text import html2text
from rich.markup import escape
from rich.text import Text

from .console import terminal
from .constants import MAX_CONTENT_WORDS
from .validation import validate_result_url

console = terminal.result

# C0 controls except tab/newline, plus DEL and C1 controls.
_UNSAFE_CONTROLS = ({c for c in range(0x20)} - {0x09, 0x0A}) | set(range(0x7F, 0xA0))


def _clean(value: object) -> str:
    """Strip terminal control characters from remote text (keep tab/newline)."""
    return str(value).translate({c: None for c in _UNSAFE_CONTROLS})


def _safe_link_target(url: str) -> str | None:
    """Return url if it is safe to embed in a Rich OSC-8 link, else None."""
    if not isinstance(url, str) or not validate_result_url(url):
        return None
    return url if _clean(url) == url else None


def print_results(
    results: list[dict[str, Any]],
    count: int,
    start_at: int = 0,
    expand: bool = False,
    max_content_words: int = MAX_CONTENT_WORDS,
) -> None:
    console.print()
    for i, result in enumerate(results[start_at : (start_at + count)], start=start_at + 1):
        raw_title = result.get("title") or "No title"
        title = escape(textwrap.shorten(_clean(raw_title), width=70, placeholder="..."))

        url = result.get("url") or ""
        if not isinstance(url, str):
            url = ""
        domain = ""
        if url:
            try:
                domain = escape(_clean(urlparse(url).netloc))
            except ValueError:
                domain = ""

        engine = result.get("engine") or ""
        template = result.get("template") or ""
        category = result.get("category") or ""

        content = result.get("content") or ""
        if not isinstance(content, str):
            content = str(content)
        content_text = _clean(html2text(content)).strip() if content else ""
        content_words = content_text.split(" ") if content_text else []
        content = None
        if max_content_words == 0:
            content = " ".join(content_words)
        elif len(content_words) > max_content_words:
            content = " ".join(content_words[:max_content_words]) + " ..."
        else:
            content = " ".join(content_words)

        try:
            terminal_width = os.get_terminal_size().columns
            wrap_width = max(1, terminal_width - 5)
        except OSError:
            wrap_width = 80
        content = textwrap.wrap(content, width=wrap_width)

        published_date = None
        if result.get("publishedDate"):
            try:
                date_str = _clean(result["publishedDate"]).strip()
                if date_str:
                    parsed_date = parse(date_str)
                    published_date = format_date(parsed_date)
            except Exception as e:
                if terminal.debug:
                    console.print(f"[dim]Error parsing date: {escape(_clean(str(e)))}[/dim]")

        console.print(
            f" [cyan]{i:>2}.[/cyan] [bold green]{title}[/bold green] [yellow]\\[{domain}][/yellow]",
        )
        if expand and url:
            console.print("     ", end="")
            target = _safe_link_target(url)
            style = f"bright_blue underline link {target}" if target else "bright_blue underline"
            console.print(Text(_clean(url), style=style), highlight=False)
        if content:
            for line in content:
                console.print(f"     {line}", markup=False, highlight=False)

        if category == "news" and published_date:
            console.print(f"     [cyan dim]{published_date}[/cyan dim]", highlight=False)
        if category == "images":
            source = result.get("source")
            resolution = result.get("resolution")
            img_src = result.get("img_src")
            if source or resolution:
                console.print(
                    f"     [cyan dim]{escape(_clean(resolution or ''))}[/cyan dim] {escape(_clean(source or ''))}"
                )
            if img_src:
                console.print("     ", end="")
                target = _safe_link_target(str(img_src))
                style = f"bright_blue underline link {target}" if target else "bright_blue underline"
                console.print(Text(_clean(img_src), style=style), highlight=False)
        if category == "videos":
            author = result.get("author")
            length = result.get("length")
            if isinstance(length, float):
                length = f"{int(length // 60):02}:{int(length % 60):02}"
            if author or length:
                console.print(
                    f"     [cyan dim]{escape(_clean(length or ''))}[/cyan dim] {escape(_clean(author or ''))}"
                )
        if category == "music" and result.get("publishedDate"):
            author = result.get("author")
            length = result.get("length")
            if isinstance(length, float):
                length = f"{int(length // 60):02}:{int(length % 60):02}"
            if author or length:
                console.print(
                    f"     [cyan dim]{escape(_clean(length or ''))}[/cyan dim] {escape(_clean(author or ''))}"
                )
        if category == "map":
            address = result.get("address")
            if isinstance(address, dict):
                house_number = address.get("house_number")
                road = address.get("road")
                locality = address.get("locality")
                postcode = address.get("postcode")
                country = address.get("country")
                console.print(
                    f"     {escape(_clean(house_number or '')) + ' ' if house_number else ''}{escape(_clean(road or ''))}\n",
                    f"    {escape(_clean(locality or ''))}, {escape(_clean(postcode or ''))}\n",
                    f"    {escape(_clean(country or ''))}",
                    highlight=False,
                )
            longitude = result.get("longitude")
            latitude = result.get("latitude")
            console.print(f"     [cyan dim]{escape(_clean(latitude))}, {escape(_clean(longitude))}[/cyan dim]")
        if category == "it":
            pass
        if category == "science":
            journal = result.get("journal")
            publisher = result.get("publisher")
            console.print(
                f"     [cyan dim][bold]{published_date + ' ' if published_date else ''}[/bold]"
                + f"{escape(_clean(journal)) + ' ' if journal else ''}"
                + f"{escape(_clean(publisher)) + ' ' if publisher else ''}[/cyan dim]",
                highlight=False,
            )
        if category == "files":
            if template == "torrent.html":
                magnet_link = result.get("magnetlink")
                seed = result.get("seed")
                leech = result.get("leech")
                filesize = result.get("filesize")
                console.print(f"     {_clean(magnet_link)}", markup=False, highlight=False)
                console.print(
                    f"     [cyan dim]{escape(_clean(filesize or ''))}[/cyan dim] "
                    f"↑{escape(_clean(seed or ''))} seeders, ↓{escape(_clean(leech or ''))} leechers"
                )
            elif template == "files.html":
                metadata = result.get("metadata")
                size = result.get("size")
                console.print(
                    f"     [cyan dim]{escape(_clean(size or ''))} {escape(_clean(metadata or ''))}[/cyan dim]"
                )
        if category == "social media":
            if published_date:
                console.print(f"     [cyan dim]{published_date}[/cyan dim]")

        raw_engines = result.get("engines")
        engines = raw_engines if isinstance(raw_engines, list) else []
        other_engines = [escape(_clean(name)) for name in engines if name != engine]
        engine_label = escape(_clean(engine))
        engine_suffix = (", " + ", ".join(other_engines)) if other_engines else ""
        console.print(f"     [dim]\\[[bold]{engine_label}[/bold]{engine_suffix}][/dim]")
        console.print()
