import json
import sys
import textwrap

import pyperclip
from html2text import html2text
from rich.markup import escape
from rich.prompt import Prompt

from .client import SearXNGClient
from .console import terminal
from .constants import (
    SAFE_SEARCH_OPTIONS,
    TIME_RANGE_OPTIONS,
    console,
    normalize_time_range,
)
from .formatter import print_results
from .session import SearchSession


def interactive_loop(
    args,
    session: SearchSession,
    searxng: SearXNGClient,
) -> None:
    results = session.results
    start_at = session.start_at

    while True:
        try:
            new_query = Prompt.ask("[bold]searxngr[/bold] [dim](? for help)[/dim] ", console=console)
        except KeyboardInterrupt:
            sys.exit(1)
        except EOFError:
            sys.exit(0)

        if new_query.strip().lower() in ["q", "quit", "exit"]:
            sys.exit(0)
        elif new_query.strip() in ["?"]:
            console.print(
                textwrap.dedent(
                    """
                - Enter a search query to perform a new search.
                - Type 'n', 'p', and 'f' to navigate to the next, previos and first page of results.
                - Type the index (1, 2, 3, etc) open the search index page in a browser.
                - Type 'o' plus the index ('o 1', 'o 2') to open the result using the secondary URL handler.
                - Type 'c' plus the index ('c 1', 'c 2') to copy the result URL to clipboard.
                - Type 'C' plus the index ('C 1', 'C 2') to copy the result content to clipboard.
                - Type 't timerange' to change the search time range (e.g. `t week`).
                - Type 'F filter' to change safe search filter (e.g `F moderate`).
                - Type 'site:example.com' to filter results by a specific site.
                - Type 'e' plus engine names to change search engines
                           (e.g., 'e duckduckgo brave', 'e +google -bing').
                - Type 'x' to toggle showing to result URL.
                - Type 's' to show the current configuration settings.
                - Type 'm words' to change the number of words to display per result before truncating
                           (e.g., `m 200` or `m 0` to disable truncation).
                - Type 'd' to toggle debug output.
                - Type 'j' plus the index ('j 1', 'j 2') to show the JSON result for the specified index.
                - Type 'q', 'quit', or 'exit' to exit the program.
                - Type '?' for this help message.
                """
                )
            )
            continue
        elif new_query.strip().isdigit() and int(new_query.strip()) in range(1, (len(results)) + 1):
            index = int(new_query.strip()) - 1
            url = results[index].get("url")
            if url:
                from .cli import open_url

                open_url(url, args.url_handler)
            else:
                terminal.error.print("[red]Error:[/red] No URL found for the selected result.")
            continue
        elif new_query.strip() == "o" or new_query.strip().startswith("o "):
            index = new_query[2:].strip()
            if not index:
                terminal.error.print("[red]Error:[/red] No index specified. Usage: o <number>")
                continue
            if index.isdigit() and int(index) in range(1, len(results) + 1):
                index = int(index) - 1
                url = results[index].get("url")
                if url:
                    from .cli import open_url

                    handler = args.secondary_url_handler if args.secondary_url_handler else args.url_handler
                    open_url(url, handler)
                else:
                    terminal.error.print("[red]Error:[/red] No URL found for the selected result.")
            else:
                terminal.error.print("[red]Error:[/red] Invalid index specified.")
            continue
        elif new_query.strip() == "c" or new_query.strip().startswith("c "):
            index = new_query[2:].strip()
            if not index:
                terminal.error.print("[red]Error:[/red] No index specified. Usage: c <number>")
                continue
            if index.isdigit() and int(index) in range(1, len(results) + 1):
                result = results[int(index) - 1]
                url = result.get("url")
                if url:
                    try:
                        pyperclip.copy(url)
                    except pyperclip.PyperclipException as exc:
                        terminal.error.print(f"[red]Error:[/red] Clipboard unavailable: {escape(str(exc))}")
                else:
                    terminal.error.print("[red]Error:[/red] No URL found for the selected result.")
            else:
                terminal.error.print("[red]Error:[/red] Invalid index specified.")
            continue
        elif new_query.strip() == "C" or new_query.strip().startswith("C "):
            index = new_query[2:].strip()
            if not index:
                terminal.error.print("[red]Error:[/red] No index specified. Usage: C <number>")
                continue
            if index.isdigit() and int(index) in range(1, len(results) + 1):
                result = results[int(index) - 1]
                category = result.get("category", None)
                template = result.get("template", None)

                if category == "images":
                    content = result.get("img_src")
                elif category == "files" and template == "torrent.html":
                    content = result.get("magnetlink")
                else:
                    content_raw = result.get("content") or ""
                    if not isinstance(content_raw, str):
                        content_raw = str(content_raw)
                    content = html2text(content_raw).strip() if content_raw else ""

                if content:
                    try:
                        pyperclip.copy(content)
                    except pyperclip.PyperclipException as exc:
                        terminal.error.print(f"[red]Error:[/red] Clipboard unavailable: {escape(str(exc))}")
                else:
                    terminal.error.print("No content found for the selected result.")
            else:
                terminal.error.print("[red]Error:[/red] Invalid index specified.")
            continue
        elif new_query.strip() == "n":
            action = session.next_page()
            start_at = session.start_at
            if action == "end":
                terminal.error.print("End of results: no more results to load.")
                continue
            if action == "render":
                print_results(
                    results,
                    count=session.display_count,
                    start_at=start_at,
                    expand=args.expand,
                    max_content_words=args.max_content_words,
                )
                continue
            break
        elif new_query.strip() == "p":
            session.previous_page()
            start_at = session.start_at
            print_results(
                results,
                count=session.display_count,
                start_at=start_at,
                expand=args.expand,
                max_content_words=args.max_content_words,
            )
            continue
        elif new_query.strip() == "f":
            session.first_page()
            start_at = session.start_at
            print_results(
                results,
                count=session.display_count,
                start_at=start_at,
                expand=args.expand,
                max_content_words=args.max_content_words,
            )
            continue
        elif new_query.strip() == "t" or new_query.strip().startswith("t "):
            time_range = new_query[2:].strip()
            normalized_time_range = normalize_time_range(time_range)
            if normalized_time_range is None:
                terminal.error.print(
                    f"[red]Error:[/red] Invalid time range '{escape(time_range)}'. Use one of: {', '.join(TIME_RANGE_OPTIONS)}"
                )
                continue
            args.time_range = normalized_time_range
            session.reset()
            break
        elif new_query.strip() == "F" or new_query.strip().startswith("F "):
            safe_search_filter = new_query[2:].strip()
            if safe_search_filter not in SAFE_SEARCH_OPTIONS:
                terminal.error.print(
                    f"[red]Error:[/red] Invalid safe search filter '{escape(safe_search_filter)}'. "
                    f"Use one of: {', '.join(SAFE_SEARCH_OPTIONS.keys())}"
                )
                continue
            else:
                args.safe_search = safe_search_filter
                console.print(f"[green]Safe search filter set to:[/green] {escape(safe_search_filter)}")
                session.reset()
                break
        elif new_query.strip() == "e" or new_query.strip().startswith("e "):
            from .constants import parse_engine_command, validate_engines

            engine_input = new_query[2:].strip()
            if not engine_input:
                terminal.error.print(
                    "[red]Error:[/red] No engine names specified. Usage: 'e +engine1 -engine2 engine3'"
                )
                continue

            to_add, to_remove, replacement_list, has_modifiers = parse_engine_command(engine_input)

            if has_modifiers and replacement_list:
                terminal.error.print("[yellow]Warning:[/yellow] Plain engine names ignored when using + or - prefixes")
                replacement_list = []

            current_engines = args.engines.copy() if args.engines else []

            if has_modifiers:
                engines_to_add = []
                engines_to_remove = []

                if to_add:
                    valid_add, invalid_add = validate_engines(to_add, searxng)
                    engines_to_add.extend(valid_add)
                    if invalid_add:
                        terminal.error.print(
                            f"[yellow]Warning:[/yellow] Invalid engines to add: {escape(', '.join(invalid_add))}"
                        )

                if to_remove:
                    valid_remove, invalid_remove = validate_engines(to_remove, searxng)
                    engines_to_remove.extend(valid_remove)
                    if invalid_remove:
                        terminal.error.print(
                            f"[yellow]Warning:[/yellow] Invalid engines to remove: {escape(', '.join(invalid_remove))}"
                        )

                if engines_to_add or engines_to_remove:
                    for engine in engines_to_remove:
                        if engine in current_engines:
                            current_engines.remove(engine)

                    for engine in engines_to_add:
                        if engine not in current_engines:
                            current_engines.append(engine)

                    args.engines = current_engines
                    console.print(f"[green]Engines updated:[/green] {escape(', '.join(current_engines))}")
                else:
                    terminal.error.print("[yellow]Warning:[/yellow] No valid engines to add or remove")
            else:
                if replacement_list:
                    valid_engines, invalid_engines = validate_engines(replacement_list, searxng)

                    if valid_engines:
                        args.engines = valid_engines
                        console.print(f"[green]Engines set to:[/green] {escape(', '.join(valid_engines))}")
                        if invalid_engines:
                            terminal.error.print(
                                f"[yellow]Warning:[/yellow] Invalid engines ignored: {escape(', '.join(invalid_engines))}"
                            )
                    else:
                        terminal.error.print(
                            "[yellow]Warning:[/yellow] No valid engines provided, keeping current selection"
                        )
                else:
                    terminal.error.print("[yellow]Warning:[/yellow] No engines specified")

            continue
        elif new_query.strip().startswith("site:"):
            site = new_query[5:].strip()
            args.site = site
            session.reset()
            break
        elif new_query.strip() == "x":
            args.expand = not args.expand
            print_results(
                results,
                count=session.display_count,
                start_at=start_at,
                expand=args.expand,
                max_content_words=args.max_content_words,
            )
            continue
        elif new_query.strip() == "s":

            def _show(value) -> str:
                return escape(str(value))

            engines = _show(", ".join(args.engines)) if args.engines else "[dim]not set[/dim]"
            categories = _show(", ".join(args.categories)) if args.categories else "[dim]not set[/dim]"
            language = _show(args.language) if args.language else "[dim]not set[/dim]"
            site = _show(args.site) if args.site else "[dim]not set[/dim]"
            console.print(
                textwrap.dedent(
                    f"""
                    SearXNG URL:       {_show(args.searxng_url)}
                    HTTP method:       {_show(args.http_method)}
                    Timeout:           {_show(args.timeout)}
                    Verify SSL:        {"enabled" if not args.no_verify_ssl else "disabled"}
                    Result per page:   {_show(args.num) if args.num > 0 else "[dim]default[/dim]"}
                    Engines:           {engines}
                    Categories:        {categories}
                    Language:          {language}
                    Safe search:       {_show(args.safe_search)}
                    Site filter:       {site}
                    Time range filter: {_show(args.time_range) if args.time_range else "[dim]not set[/dim]"}
                    Expand URLs:       {"enabled" if args.expand else "[dim]disabled[/dim]"}
                    Max Content Words: {
                        _show(args.max_content_words) if args.max_content_words != 0 else "[dim]disabled[/dim]"
                    }
                    URL Handler:       {_show(args.url_handler)}
                    Secondary Handler: {
                        _show(args.secondary_url_handler) if args.secondary_url_handler else "[dim]not set[/dim]"
                    }
                    """
                )
            )
            continue
        elif new_query.strip() == "m" or new_query.strip().startswith("m "):
            max_words_str = new_query[2:].strip()
            if not max_words_str:
                terminal.error.print("[red]Error:[/red] No max words value specified. Usage: m <number>")
                continue
            try:
                max_words = int(max_words_str)
                if max_words < 0:
                    raise ValueError
                args.max_content_words = max_words
                console.print(f"[green]Max content words set to:[/green] {max_words}")
                print_results(
                    results,
                    count=session.display_count,
                    start_at=start_at,
                    expand=args.expand,
                    max_content_words=args.max_content_words,
                )
                continue
            except ValueError:
                terminal.error.print("[red]Error:[/red] Invalid value. Please enter a non-negative integer.")
            continue
        elif new_query.strip() == "d":
            debug_enabled = terminal.toggle_debug()
            console.print(f"Debug mode {'enabled' if debug_enabled else 'disabled'}")
            continue
        elif new_query.strip() == "j" or new_query.strip().startswith("j "):
            index = new_query[2:].strip()
            if not index:
                terminal.error.print("[red]Error:[/red] No index specified. Usage: j <number>")
                continue
            if index.isdigit() and int(index) in range(1, len(results) + 1):
                index = int(index) - 1
                console.print(json.dumps(results[index], indent=2, ensure_ascii=False), markup=False)
            else:
                terminal.error.print("[red]Error:[/red] Invalid index specified.")
            continue
        elif new_query.strip() != "":
            session.reset(new_query.strip())
            break
