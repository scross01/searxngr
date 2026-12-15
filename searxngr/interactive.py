import argparse
import json
import sys
import textwrap
from collections.abc import Callable
from dataclasses import dataclass
from typing import Literal

import pyperclip
from html2text import html2text
from rich.markup import escape
from rich.prompt import Prompt

from .client import SearXNGClient
from .console import terminal
from .constants import SAFE_SEARCH_OPTIONS
from .engines import _warn_engine_validation_skipped, parse_engine_command, validate_engines
from .formatter import print_results
from .session import SearchSession
from .urls import open_url
from .validation import is_valid_safe_search, resolve_time_range

console = terminal.result

_Outcome = Literal["continue", "break", "exit"]
_CONTINUE: _Outcome = "continue"
_BREAK: _Outcome = "break"
_EXIT: _Outcome = "exit"

_HELP_TEXT = textwrap.dedent(
    """
    - Enter a search query to perform a new search.
    - Type 'n', 'p', and 'f' to navigate to the next, previous and first page of results.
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


@dataclass
class _PromptState:
    args: argparse.Namespace
    session: SearchSession
    searxng: SearXNGClient


def _render_results(session: SearchSession, args: argparse.Namespace, start_at: int) -> None:
    print_results(
        session.results,
        count=session.display_count,
        start_at=start_at,
        expand=args.expand,
        max_content_words=args.max_content_words,
    )


def _parse_result_index(token: str, results: list) -> int | None:
    """Return the zero-based index for a 1-based user token, or None."""
    if token.isdigit() and 1 <= int(token) <= len(results):
        return int(token) - 1
    return None


def _copy_to_clipboard(value: object) -> None:
    """Copy a possibly non-string payload, reporting backend failures."""
    text = value if isinstance(value, str) else str(value)
    try:
        pyperclip.copy(text)
    except pyperclip.PyperclipException as exc:
        terminal.error.print(f"[red]Error:[/red] Clipboard unavailable: {escape(str(exc))}")


def _handle_help(state: _PromptState) -> _Outcome:
    console.print(_HELP_TEXT)
    return _CONTINUE


def _handle_open_index(state: _PromptState, index: int) -> _Outcome:
    url = state.session.results[index].get("url")
    if url:
        open_url(url, state.args.url_handler)
    else:
        terminal.error.print("[red]Error:[/red] No URL found for the selected result.")
    return _CONTINUE


def _handle_open_secondary(state: _PromptState, argument: str) -> _Outcome:
    token = argument.strip()
    if not token:
        terminal.error.print("[red]Error:[/red] No index specified. Usage: o <number>")
        return _CONTINUE
    index = _parse_result_index(token, state.session.results)
    if index is None:
        terminal.error.print("[red]Error:[/red] Invalid index specified.")
        return _CONTINUE
    url = state.session.results[index].get("url")
    if not url:
        terminal.error.print("[red]Error:[/red] No URL found for the selected result.")
        return _CONTINUE
    handler = state.args.secondary_url_handler if state.args.secondary_url_handler else state.args.url_handler
    open_url(url, handler)
    return _CONTINUE


def _handle_copy_url(state: _PromptState, argument: str) -> _Outcome:
    token = argument.strip()
    if not token:
        terminal.error.print("[red]Error:[/red] No index specified. Usage: c <number>")
        return _CONTINUE
    index = _parse_result_index(token, state.session.results)
    if index is None:
        terminal.error.print("[red]Error:[/red] Invalid index specified.")
        return _CONTINUE
    url = state.session.results[index].get("url")
    if url:
        _copy_to_clipboard(url)
    else:
        terminal.error.print("[red]Error:[/red] No URL found for the selected result.")
    return _CONTINUE


def _handle_copy_content(state: _PromptState, argument: str) -> _Outcome:
    token = argument.strip()
    if not token:
        terminal.error.print("[red]Error:[/red] No index specified. Usage: C <number>")
        return _CONTINUE
    index = _parse_result_index(token, state.session.results)
    if index is None:
        terminal.error.print("[red]Error:[/red] Invalid index specified.")
        return _CONTINUE
    result = state.session.results[index]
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
        _copy_to_clipboard(content)
    else:
        terminal.error.print("No content found for the selected result.")
    return _CONTINUE


def _handle_json(state: _PromptState, argument: str) -> _Outcome:
    token = argument.strip()
    if not token:
        terminal.error.print("[red]Error:[/red] No index specified. Usage: j <number>")
        return _CONTINUE
    index = _parse_result_index(token, state.session.results)
    if index is None:
        terminal.error.print("[red]Error:[/red] Invalid index specified.")
        return _CONTINUE
    console.print(json.dumps(state.session.results[index], indent=2, ensure_ascii=False), markup=False)
    return _CONTINUE


def _handle_next(state: _PromptState) -> _Outcome:
    action = state.session.next_page()
    if action == "end":
        terminal.error.print("End of results: no more results to load.")
        return _CONTINUE
    if action == "render":
        _render_results(state.session, state.args, state.session.start_at)
        return _CONTINUE
    return _BREAK


def _handle_previous(state: _PromptState) -> _Outcome:
    state.session.previous_page()
    _render_results(state.session, state.args, state.session.start_at)
    return _CONTINUE


def _handle_first(state: _PromptState) -> _Outcome:
    state.session.first_page()
    _render_results(state.session, state.args, state.session.start_at)
    return _CONTINUE


def _handle_time_range(state: _PromptState, argument: str) -> _Outcome:
    normalized_time_range, time_range_error = resolve_time_range(argument.strip())
    if time_range_error is not None:
        terminal.error.print(f"[red]Error:[/red] {escape(time_range_error)}")
        return _CONTINUE
    state.args.time_range = normalized_time_range
    state.session.reset()
    return _BREAK


def _handle_safe_search(state: _PromptState, argument: str) -> _Outcome:
    safe_search_filter = argument.strip()
    if not is_valid_safe_search(safe_search_filter):
        terminal.error.print(
            f"[red]Error:[/red] Invalid safe search filter '{escape(safe_search_filter)}'. "
            f"Use one of: {', '.join(SAFE_SEARCH_OPTIONS.keys())}"
        )
        return _CONTINUE
    state.args.safe_search = safe_search_filter
    console.print(f"[green]Safe search filter set to:[/green] {escape(safe_search_filter)}")
    state.session.reset()
    return _BREAK


def _handle_engines(state: _PromptState, argument: str) -> _Outcome:
    engine_input = argument.strip()
    if not engine_input:
        terminal.error.print("[red]Error:[/red] No engine names specified. Usage: 'e +engine1 -engine2 engine3'")
        return _CONTINUE

    to_add, to_remove, replacement_list, has_modifiers = parse_engine_command(engine_input)

    if has_modifiers and replacement_list:
        terminal.error.print("[yellow]Warning:[/yellow] Plain engine names ignored when using + or - prefixes")
        replacement_list = []

    current_engines = state.args.engines.copy() if state.args.engines else []

    if has_modifiers:
        engines_to_add = []
        engines_to_remove = []

        available_names = None
        fetch_error = None
        if to_add or to_remove:
            try:
                available_names = {engine["name"] for engine in state.searxng.engines()}
            except Exception as exc:
                fetch_error = exc

        if fetch_error is not None:
            _warn_engine_validation_skipped(fetch_error)
            engines_to_add.extend(to_add)
            engines_to_remove.extend(to_remove)
        else:
            if to_add:
                valid_add, invalid_add = validate_engines(to_add, state.searxng, available_names)
                engines_to_add.extend(valid_add)
                if invalid_add:
                    terminal.error.print(
                        f"[yellow]Warning:[/yellow] Invalid engines to add: {escape(', '.join(invalid_add))}"
                    )

            if to_remove:
                valid_remove, invalid_remove = validate_engines(to_remove, state.searxng, available_names)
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

            state.args.engines = current_engines
            console.print(f"[green]Engines updated:[/green] {escape(', '.join(current_engines))}")
        else:
            terminal.error.print("[yellow]Warning:[/yellow] No valid engines to add or remove")
    else:
        if replacement_list:
            valid_engines, invalid_engines = validate_engines(replacement_list, state.searxng)

            if valid_engines:
                state.args.engines = valid_engines
                console.print(f"[green]Engines set to:[/green] {escape(', '.join(valid_engines))}")
                if invalid_engines:
                    terminal.error.print(
                        f"[yellow]Warning:[/yellow] Invalid engines ignored: {escape(', '.join(invalid_engines))}"
                    )
            else:
                terminal.error.print("[yellow]Warning:[/yellow] No valid engines provided, keeping current selection")
        else:
            terminal.error.print("[yellow]Warning:[/yellow] No engines specified")

    return _CONTINUE


def _handle_expand(state: _PromptState) -> _Outcome:
    state.args.expand = not state.args.expand
    _render_results(state.session, state.args, state.session.start_at)
    return _CONTINUE


def _handle_settings(state: _PromptState) -> _Outcome:
    def _show(value) -> str:
        return escape(str(value))

    args = state.args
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
            Max Content Words: {_show(args.max_content_words) if args.max_content_words != 0 else "[dim]disabled[/dim]"}
            URL Handler:       {_show(args.url_handler)}
            Secondary Handler: {
                _show(args.secondary_url_handler) if args.secondary_url_handler else "[dim]not set[/dim]"
            }
            """
        )
    )
    return _CONTINUE


def _handle_max_words(state: _PromptState, argument: str) -> _Outcome:
    max_words_str = argument.strip()
    if not max_words_str:
        terminal.error.print("[red]Error:[/red] No max words value specified. Usage: m <number>")
        return _CONTINUE
    try:
        max_words = int(max_words_str)
        if max_words < 0:
            raise ValueError
    except ValueError:
        terminal.error.print("[red]Error:[/red] Invalid value. Please enter a non-negative integer.")
        return _CONTINUE
    state.args.max_content_words = max_words
    console.print(f"[green]Max content words set to:[/green] {max_words}")
    _render_results(state.session, state.args, state.session.start_at)
    return _CONTINUE


def _handle_debug(state: _PromptState) -> _Outcome:
    debug_enabled = terminal.toggle_debug()
    console.print(f"Debug mode {'enabled' if debug_enabled else 'disabled'}")
    return _CONTINUE


_ExactHandler = Callable[[_PromptState], _Outcome]
_ArgumentHandler = Callable[[_PromptState, str], _Outcome]

_EXACT_COMMANDS: dict[str, _ExactHandler] = {
    "?": _handle_help,
    "n": _handle_next,
    "p": _handle_previous,
    "f": _handle_first,
    "x": _handle_expand,
    "s": _handle_settings,
    "d": _handle_debug,
}

_ARGUMENT_COMMANDS: dict[str, _ArgumentHandler] = {
    "o": _handle_open_secondary,
    "c": _handle_copy_url,
    "C": _handle_copy_content,
    "t": _handle_time_range,
    "F": _handle_safe_search,
    "e": _handle_engines,
    "m": _handle_max_words,
    "j": _handle_json,
}

_EXIT_COMMANDS = frozenset({"q", "quit", "exit"})


def _dispatch(state: _PromptState, command: str) -> _Outcome:
    if command.lower() in _EXIT_COMMANDS:
        return _EXIT

    handler = _EXACT_COMMANDS.get(command)
    if handler is not None:
        return handler(state)

    name, _, argument = command.partition(" ")
    argument_handler = _ARGUMENT_COMMANDS.get(name)
    if argument_handler is not None:
        return argument_handler(state, argument)

    index = _parse_result_index(command, state.session.results)
    if index is not None:
        return _handle_open_index(state, index)

    if command.startswith("site:"):
        state.args.site = command[5:].strip()
        state.session.reset()
        return _BREAK

    state.session.reset(command)
    return _BREAK


def interactive_loop(
    args: argparse.Namespace,
    session: SearchSession,
    searxng: SearXNGClient,
) -> None:
    state = _PromptState(args=args, session=session, searxng=searxng)

    while True:
        try:
            raw = Prompt.ask("[bold]searxngr[/bold] [dim](? for help)[/dim] ", console=console)
        except KeyboardInterrupt:
            sys.exit(1)
        except EOFError:
            sys.exit(0)

        command = raw.strip()
        if not command:
            continue

        outcome = _dispatch(state, command)
        if outcome == _BREAK:
            break
        if outcome == _EXIT:
            sys.exit(0)
