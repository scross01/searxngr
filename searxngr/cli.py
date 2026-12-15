import argparse
import atexit
import json
import os
import platform
import random
import shlex
import shutil
import subprocess
import sys

from rich.markup import escape
from rich.table import Table

from .__version__ import __version__
from .client import (
    SearXNGClient,
    SearXNGError,
    error_console,
)
from .config import SearxngrConfig
from .console import terminal
from .constants import (
    SAFE_SEARCH_OPTIONS,
    SEARXNG_CATEGORIES,
    TIME_RANGE_OPTIONS,
    URL_HANDLER,
    bounded_retry_int,
    console,
    non_negative_int,
    normalize_time_range,
    positive_finite_float,
)
from .formatter import print_results
from .interactive import interactive_loop
from .session import SearchSession


def parse_pre_args() -> argparse.Namespace:
    pre_parser = argparse.ArgumentParser(add_help=False)
    pre_parser.add_argument("--searxng-url", type=str, dest="searxng_url")
    pre_parser.add_argument("--version", "-v", action="store_true", dest="version")
    pre_parser.add_argument("--config", action="store_true", dest="config")
    pre_parser.add_argument("--list-categories", action="store_true", dest="list_categories")
    pre_parser.add_argument("--list-engines", action="store_true", dest="list_engines")
    pre_parser.add_argument("--help", "-h", action="store_true", dest="help")
    return pre_parser.parse_known_args()[0]


def open_url(url: str, url_handler: str) -> bool:
    from .constants import validate_result_url

    if not validate_result_url(url):
        error_console.print(f"[red]Error:[/red] Refusing to open non-http(s) URL: {escape(url)}")
        return False
    try:
        command = shlex.split(url_handler)
        command.append(url)
        subprocess.run(command, check=True)
        return True
    except FileNotFoundError:
        error_console.print(
            f"[yellow]Warning:[/yellow] URL handler '{escape(url_handler)}' not found, "
            "update configuration or set --url-handler"
        )
        return False
    except subprocess.CalledProcessError as e:
        error_console.print(f"[red]Error opening URL:[/red] {escape(str(e))}")
        return False


def handle_results(
    results: list,
    args: argparse.Namespace,
    start_at: int = 0,
    count: int | None = None,
) -> tuple[bool, list]:
    if args.json:
        print(json.dumps(results, indent=2))
        return (False, results)

    if not results:
        console.print("\nNo results found or an error occurred during the search.\n")
        return (True, results)

    if args.first:
        url = results[0].get("url")
        if url:
            open_url(url, args.url_handler)
        else:
            error_console.print("[red]Error:[/red] No URL found in result")
        return (False, results)

    if args.lucky:
        result = random.choice(results)
        url = result.get("url")
        if url:
            open_url(url, args.url_handler)
        else:
            error_console.print(f"[red]Error:[/red] No URL found in result {escape(str(result))}")
        return (False, results)

    print_results(
        results,
        count=args.num if count is None else count,
        start_at=start_at,
        expand=args.expand,
        max_content_words=args.max_content_words,
    )
    return (True, results)


def format_reliability(raw) -> str | None:
    """Render a reliability score for the engine table, tolerating junk text."""
    if raw is None or raw == "":
        return None
    try:
        score = int(raw)
    except (TypeError, ValueError):
        return escape(str(raw))
    if score == 0:
        return f"[red]{score}[/red]"
    if score < 100:
        return f"[yellow]{score}[/yellow]"
    return f"[green]{score}[/green]"


def create_parser(cfg: SearxngrConfig) -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Perform a search using SearXNG")
    parser.add_argument(
        "query",
        type=str,
        nargs="*",
        metavar="QUERY",
        help="search query (optional if -q/--query is used)",
    )
    parser.add_argument(
        "-q",
        "--query",
        type=str,
        dest="query_opt",
        metavar="QUERY",
        help="explicit search query (alternative to positional query)",
    )
    parser.add_argument(
        "--searxng-url",
        type=str,
        default=cfg.searxng_url,
        metavar="SEARXNG_URL",
        help=f"SearXNG instance URL (default: {cfg.searxng_url if cfg.searxng_url else 'NOT SET'})",
    )
    parser.add_argument(
        "-c",
        "--categories",
        type=str,
        nargs="*",
        default=cfg.categories,
        metavar="CATEGORY",
        help=f"list of categories to search in: {', '.join(SEARXNG_CATEGORIES)} (default: {cfg.categories})",
    )
    parser.add_argument(
        "--config",
        action="store_true",
        help="open the default configuration file using system text editor",
    )
    parser.add_argument(
        "-d",
        "--debug",
        action="store_true",
        default=cfg.debug,
        help="show debug output",
    )
    parser.add_argument(
        "-e",
        "--engines",
        type=str,
        nargs="*",
        default=cfg.engines,
        metavar="ENGINE",
        help=f"list of engines to use for the search (default: {' '.join(cfg.engines) if cfg.engines else 'NOT SET'})",
    )
    parser.add_argument(
        "-x",
        "--expand",
        action="store_true",
        default=cfg.expand,
        help="Show complete url in search results",
    )
    parser.add_argument(
        "-j",
        "--first",
        action="store_true",
        help="open the first result in web browser and exit",
    )
    parser.add_argument(
        "--http-method",
        type=str,
        default=cfg.http_method,
        choices=["GET", "POST"],
        metavar="METHOD",
        help="HTTP method to use for search requests. GET or POST "
        f"(default: {cfg.http_method.upper() if cfg.http_method else 'GET'})",
    )
    parser.add_argument(
        "--timeout",
        type=positive_finite_float,
        default=cfg.http_timeout,
        metavar="SECONDS",
        help=f"HTTP request timeout in seconds (default: {cfg.http_timeout})",
    )
    parser.add_argument(
        "--retries",
        type=bounded_retry_int,
        choices=range(6),
        default=cfg.retries,
        help="retries per request for transient transport/5xx failures (default: 2)",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="output one server page of search results in JSON format and exit (pagination options do not aggregate multiple JSON pages)",
    )
    parser.add_argument(
        "-l",
        "--language",
        type=str,
        default=cfg.language,
        metavar="LANGUAGE",
        help="search results in a specific language (e.g., 'en', 'de', 'fr')"
        + (f" (default: {cfg.language})" if cfg.language else ""),
    )
    parser.add_argument(
        "--list-categories",
        action="store_true",
        help="list available categories",
    )
    parser.add_argument(
        "--list-engines",
        action="store_true",
        help="list available engines",
    )
    parser.add_argument(
        "--lucky",
        action="store_true",
        help="opens a random result in web browser and exit",
    )
    parser.add_argument(
        "--no-verify-ssl",
        action="store_true",
        default=cfg.no_verify_ssl,
        help="do not verify SSL certificates of server  (not recommended)",
    )
    parser.add_argument(
        "--nocolor",
        action="store_true",
        default=cfg.no_color,
        help="disable colored output",
    )
    parser.add_argument(
        "--np",
        "--noprompt",
        action="store_true",
        help="just search and exit, do not prompt",
    )
    parser.add_argument(
        "--noua",
        action="store_true",
        default=cfg.no_user_agent,
        help="disable user agent",
    )
    parser.add_argument(
        "-n",
        "--num",
        type=non_negative_int,
        default=cfg.result_count,
        metavar="N",
        help=f"show N results per page in text mode (default: {cfg.result_count}); N=0 uses the servers default per page; --json always returns one server page",
    )
    parser.add_argument(
        "--safe-search",
        type=str,
        default=cfg.safe_search,
        metavar="FILTER",
        help=f"Filter results for safe search. Use 'none', 'moderate', or 'strict' (default: {cfg.safe_search})",
    )
    parser.add_argument(
        "-w",
        "--site",
        type=str,
        metavar="SITE",
        help="search sites using site: operator",
    )
    parser.add_argument(
        "-t",
        "--time-range",
        type=str,
        metavar="TIME_RANGE",
        help=f"search results within a specific time range ({', '.join(TIME_RANGE_OPTIONS)})",
    )
    parser.add_argument(
        "--unsafe",
        action="store_true",
        help="allow unsafe search results (same as --safe-search none)",
    )
    parser.add_argument(
        "--url-handler",
        type=str,
        default=cfg.url_handler,
        metavar="UTIL",
        help=f"Command to open URLs in the browser (default: {cfg.url_handler})",
    )
    parser.add_argument(
        "--secondary-url-handler",
        type=str,
        default=cfg.secondary_url_handler,
        metavar="UTIL",
        help=(
            "Command to open URLs using secondary handler "
            f"(default: {cfg.secondary_url_handler if cfg.secondary_url_handler else 'not set'})"
        ),
    )
    parser.add_argument(
        "-v",
        "--version",
        action="store_true",
        help="show program's version number and exit",
    )
    parser.add_argument(
        "-F",
        "--files",
        action="store_true",
        help="show results from files section. (same as --categories files)",
    )
    parser.add_argument(
        "-M",
        "--music",
        action="store_true",
        help="show results from music section. (same as --categories music)",
    )
    parser.add_argument(
        "-N",
        "--news",
        action="store_true",
        help="show results from news section. (same as --categories news)",
    )
    parser.add_argument(
        "-S",
        "--social",
        action="store_true",
        help=("show results from social media section. (same as --categories social+media)"),
    )
    parser.add_argument(
        "-V",
        "--videos",
        action="store_true",
        help="show results from videos section. (same as --categories videos)",
    )
    parser.add_argument(
        "-m",
        "--max-content-words",
        type=non_negative_int,
        default=cfg.max_content_words,
        metavar="N",
        help=f"maximum number of words to display in result content before truncating (default: {cfg.max_content_words}); N=0 disables truncation",
    )
    return parser


def main() -> None:
    pre_args = parse_pre_args()

    skip_config_creation = not pre_args.config

    cfg = SearxngrConfig(skip_config_creation=skip_config_creation)

    parser = create_parser(cfg)
    args = parser.parse_args()

    query = ""
    if args.query:
        query = " ".join(args.query)
    if hasattr(args, "query_opt") and args.query_opt:
        query = args.query_opt

    terminal.configure(history=[query], no_color=args.nocolor, debug=args.debug)
    if terminal.debug:
        error_console.print(f"Config: {args}")

    if getattr(cfg, "load_error", None) and not args.config and not pre_args.version:
        error_console.print(f"[red]Error:[/red] {escape(cfg.load_error)}")
        sys.exit(1)

    if args.config:
        if not os.path.exists(cfg.config_file):
            cfg.create_config_file()
            sys.exit(0)
        console.print(f"opening {cfg.config_file}")
        editor = os.environ.get("EDITOR")
        if not editor:
            system = platform.system()
            if system == "Linux":
                fallback = "xdg-open"
            elif system == "Darwin":
                fallback = "open"
            elif system == "Windows":
                fallback = "notepad"
            else:
                fallback = None

            if fallback and shutil.which(fallback):
                editor = fallback
            else:
                error_console.print(
                    "[red]Error:[/red] No editor found. Set $EDITOR environment variable or install an editor."
                )
                sys.exit(1)
        try:
            subprocess.run(shlex.split(editor) + [cfg.config_file], check=True)
        except FileNotFoundError:
            error_console.print(f"[red]Error:[/red] Editor '{escape(editor)}' not found.")
            error_console.print("Set the EDITOR environment variable or install an editor.")
            sys.exit(1)
        except subprocess.CalledProcessError as e:
            error_console.print(f"[red]Error opening editor:[/red] {escape(str(e))}")
            sys.exit(1)
        sys.exit(0)
    if args.version:
        console.print(__version__)
        sys.exit(0)
    if pre_args.help:
        parser.print_help()
        sys.exit(0)

    if not args.searxng_url:
        error_console.print(
            "[red]Error:[/red] No SearXNG instance URL set. Use --searxng-url or run `searxngr --config`"
        )
        error_console.print("Run `searxngr --help` for more options")
        sys.exit(1)
    from .constants import validate_url_syntax

    if not validate_url_syntax(args.searxng_url):
        error_console.print(
            f"[red]Error:[/red] Invalid SearXNG instance URL: {escape(args.searxng_url)}. "
            "URL must start with http:// or https:// followed by a hostname."
        )
        sys.exit(1)
    if args.safe_search and args.safe_search not in SAFE_SEARCH_OPTIONS:
        error_console.print("[red]Error:[/red] Invalid safe search option. Use 'none', 'moderate', or 'strict'")
        sys.exit(1)
    if args.news and args.videos:
        error_console.print("[red]Error:[/red] You can only use one of --news or --videos at a time.")
        sys.exit(1)
    if args.time_range:
        normalized_time_range = normalize_time_range(args.time_range)
        if normalized_time_range is None:
            error_console.print(
                "[red]Error:[/red] Invalid time range format. Use 'd', 'day', 'w', 'week', 'm', 'month', or 'y', 'year'"
            )
            sys.exit(1)
        args.time_range = normalized_time_range
    if isinstance(args.categories, list):
        for category in args.categories:
            if not cfg.validate_category(category):
                sys.exit(1)
    elif isinstance(args.categories, str):
        if not cfg.validate_category(args.categories):
            sys.exit(1)
        args.categories = [args.categories]
    if args.files:
        args.categories = ["files"]
    if args.music:
        args.categories = ["music"]
    if args.news:
        args.categories = ["news"]
    if args.social:
        args.categories = ["social+media"]
    if args.videos:
        args.categories = ["videos"]
    if args.first:
        args.num = 1
    if args.unsafe:
        args.safe_search = "none"

    from .constants import validate_url_handler

    if args.url_handler and not validate_url_handler(args.url_handler):
        error_console.print(
            f"[yellow]Warning:[/yellow] The url-handler command '{escape(args.url_handler)}' is not found or not executable."
        )
        error_console.print("Make sure the command exists in your PATH or provide a full path to the executable.")
        error_console.print(
            f"[dim]Default commands for your platform: {URL_HANDLER.get(platform.system(), 'unknown')}[/dim]"
        )
    if args.secondary_url_handler and not validate_url_handler(args.secondary_url_handler):
        error_console.print(
            f"[yellow]Warning:[/yellow] The secondary-url-handler command "
            f"'{escape(args.secondary_url_handler)}' is not found or not executable."
        )
        error_console.print("Make sure the command exists in your PATH or provide a full path to the executable.")
        error_console.print(
            f"[dim]Default commands for your platform: {URL_HANDLER.get(platform.system(), 'unknown')}[/dim]"
        )

    if not 0 <= args.retries <= 5:
        parser.error("--retries must be between 0 and 5")

    searxng = SearXNGClient(
        url=args.searxng_url,
        username=cfg.searxng_username,
        password=cfg.searxng_password,
        verify_ssl=not args.no_verify_ssl,
        no_user_agent=args.noua,
        timeout=args.timeout,
        retries=args.retries,
    )
    atexit.register(searxng.close)

    if args.list_engines:
        try:
            engines = searxng.engines()
        except SearXNGError as e:
            error_console.print(f"[red]Error:[/red] {escape(str(e))}")
            sys.exit(1)

        table = Table()
        table.add_column("Engine", style="cyan", no_wrap=True)
        table.add_column("URL")
        table.add_column("!bang", style="green", no_wrap=True)
        table.add_column("Categories")
        table.add_column("Reliability", justify="right")

        for engine in engines:
            reliability = format_reliability(engine["reliability"])

            table.add_row(
                escape(engine["name"]) + (f" [red]({escape(str(engine['errors']))})[/red]" if engine["errors"] else ""),
                escape(engine["url"]),
                escape(" ".join(engine["bangs"])),
                escape(" ".join(engine["categories"])),
                reliability,
            )
        console.print(table)
        sys.exit(0)
    if args.list_categories:
        try:
            categories = searxng.categories()
        except SearXNGError as e:
            error_console.print(f"[red]Error:[/red] {escape(str(e))}")
            sys.exit(1)
        table = Table(leading=True)
        table.add_column("Category", style="cyan", no_wrap=True)
        table.add_column("Engines")
        for category in categories.keys():
            c = list(categories[category])
            c.sort()
            table.add_row(escape(category), escape(",".join(c)))
        console.print(table)
        sys.exit(0)

    if query == "":
        parser.print_usage()
        sys.exit(0)

    session = SearchSession(query=query, page_size=args.num)

    while True:
        pages_fetched = 0
        page_limit = 1 if session.page_size == 0 else 10
        while pages_fetched < page_limit:
            if page_limit != 1 and session.results and not session.needs_more_results():
                break
            try:
                query_results = searxng.search(
                    session.query,
                    safe_search=args.safe_search,
                    engines=args.engines,
                    language=args.language,
                    time_range=args.time_range,
                    site=args.site,
                    pageno=session.pageno,
                    http_method=args.http_method.upper(),
                    categories=args.categories,
                )
            except SearXNGError as e:
                error_console.print(f"Error: {e}", markup=False)
                if session.results:
                    break
                sys.exit(1)
            new_results = session.add_page(query_results)
            pages_fetched += 1
            if not new_results and session.results and pages_fetched > 1:
                error_console.print("End of results: no more results to load.")
            if args.json or not new_results:
                break

        continue_loop, _ = handle_results(
            session.results,
            args,
            session.start_at,
            session.display_count,
        )
        if not continue_loop:
            sys.exit(0)

        if args.np or not sys.stdin.isatty() or not sys.stdout.isatty():
            sys.exit(0)

        interactive_loop(args, session, searxng)


if __name__ == "__main__":
    main()
