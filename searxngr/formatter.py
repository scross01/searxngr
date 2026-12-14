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
from .constants import MAX_CONTENT_WORDS, console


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
        title = escape(textwrap.shorten(str(raw_title), width=70, placeholder="..."))

        url = result.get("url") or ""
        if not isinstance(url, str):
            url = ""
        domain = ""
        if url:
            parsed_url = urlparse(url)
            domain = escape(parsed_url.netloc)

        engine = result.get("engine") or ""
        template = result.get("template") or ""
        category = result.get("category") or ""

        content = result.get("content") or ""
        if not isinstance(content, str):
            content = str(content)
        content_text = html2text(content).strip() if content else ""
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
                date_str = str(result["publishedDate"]).strip()
                if date_str:
                    parsed_date = parse(date_str)
                    published_date = format_date(parsed_date)
            except Exception as e:
                if terminal.debug:
                    console.print(f"[dim]Error parsing date: {escape(str(e))}[/dim]")

        console.print(
            f" [cyan]{i:>2}.[/cyan] [bold green]{title}[/bold green] [yellow]\\[{domain}][/yellow]",
        )
        if expand and url:
            console.print("     ", end="")
            console.print(Text(url, style=f"bright_blue underline link {url}"), highlight=False)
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
                console.print(f"     [cyan dim]{escape(str(resolution or ''))}[/cyan dim] {escape(str(source or ''))}")
            if img_src:
                console.print("     ", end="")
                console.print(Text(str(img_src), style=f"bright_blue underline link {img_src}"), highlight=False)
        if category == "videos":
            author = result.get("author")
            length = result.get("length")
            if isinstance(length, float):
                length = f"{int(length // 60):02}:{int(length % 60):02}"
            if author or length:
                console.print(f"     [cyan dim]{escape(str(length or ''))}[/cyan dim] {escape(str(author or ''))}")
        if category == "music" and result.get("publishedDate"):
            author = result.get("author")
            length = result.get("length")
            if isinstance(length, float):
                length = f"{int(length // 60):02}:{int(length % 60):02}"
            if author or length:
                console.print(f"     [cyan dim]{escape(str(length or ''))}[/cyan dim] {escape(str(author or ''))}")
        if category == "map":
            address = result.get("address")
            if isinstance(address, dict):
                house_number = address.get("house_number")
                road = address.get("road")
                locality = address.get("locality")
                postcode = address.get("postcode")
                country = address.get("country")
                console.print(
                    f"     {escape(str(house_number or '')) + ' ' if house_number else ''}{escape(str(road or ''))}\n",
                    f"    {escape(str(locality or ''))}, {escape(str(postcode or ''))}\n",
                    f"    {escape(str(country or ''))}",
                    highlight=False,
                )
            longitude = result.get("longitude")
            latitude = result.get("latitude")
            console.print(f"     [cyan dim]{escape(str(latitude))}, {escape(str(longitude))}[/cyan dim]")
        if category == "it":
            pass
        if category == "science":
            journal = result.get("journal")
            publisher = result.get("publisher")
            console.print(
                f"     [cyan dim][bold]{published_date + ' ' if published_date else ''}[/bold]"
                + f"{escape(str(journal)) + ' ' if journal else ''}"
                + f"{escape(str(publisher)) + ' ' if publisher else ''}[/cyan dim]",
                highlight=False,
            )
        if category == "files":
            if template == "torrent.html":
                magnet_link = result.get("magnetlink")
                seed = result.get("seed")
                leech = result.get("leech")
                filesize = result.get("filesize")
                console.print(f"     {magnet_link}", markup=False, highlight=False)
                console.print(
                    f"     [cyan dim]{escape(str(filesize or ''))}[/cyan dim] "
                    f"↑{escape(str(seed or ''))} seeders, ↓{escape(str(leech or ''))} leechers"
                )
            elif template == "files.html":
                metadata = result.get("metadata")
                size = result.get("size")
                console.print(f"     [cyan dim]{escape(str(size or ''))} {escape(str(metadata or ''))}[/cyan dim]")
        if category == "social media":
            if published_date:
                console.print(f"     [cyan dim]{published_date}[/cyan dim]")

        raw_engines = result.get("engines")
        engines = raw_engines if isinstance(raw_engines, list) else []
        other_engines = [escape(str(name)) for name in engines if name != engine]
        engine_label = escape(str(engine))
        engine_suffix = (", " + ", ".join(other_engines)) if other_engines else ""
        console.print(f"     [dim]\\[[bold]{engine_label}[/bold]{engine_suffix}][/dim]")
        console.print()
