import argparse
import math
import shlex
import shutil
from urllib.parse import urlparse

from rich.markup import escape

from .__version__ import __version__
from .console import terminal

console = terminal.result

SAMPLE_SEARXNG_URL = "https://searxng.example.com"
SEARXNG_URL = ""
RESULT_COUNT = 10
SAFE_SEARCH = "strict"
ENGINES = None
EXPAND = False
CONFIG_FILE = "config.ini"
HTTP_METHOD = "GET"
HTTP_TIMEOUT = 30.0
USER_AGENT = f"searxngr/{__version__}"
CATEGORIES = None

MAX_CONTENT_WORDS = 128
PREFERENCES_URL_PATH = "/preferences"

SAFE_SEARCH_OPTIONS = {
    "none": "0",
    "moderate": "1",
    "strict": "2",
}

URL_HANDLER = {
    "Darwin": "open",
    "Linux": "xdg-open",
    "Windows": "explorer",
}

SECONDARY_URL_HANDLER = None

DEFAULT_EDITOR = {
    "Darwin": "open -t",
    "Linux": "xdg-open",
    "Windows": "notepad",
}

TIME_RANGE_OPTIONS = ["day", "week", "month", "year"]
TIME_RANGE_SHORT_OPTIONS = ["d", "w", "m", "y"]
TIME_RANGE_SHORT_TO_LONG = {"d": "day", "w": "week", "m": "month", "y": "year"}

SEARXNG_CATEGORIES = [
    "general",
    "news",
    "videos",
    "images",
    "music",
    "map",
    "science",
    "it",
    "files",
    "social+media",
]


def normalize_time_range(value: str) -> str | None:
    if value in TIME_RANGE_OPTIONS:
        return value
    return TIME_RANGE_SHORT_TO_LONG.get(value)


def resolve_time_range(value: str) -> tuple[str | None, str | None]:
    """Return (normalized, error). Exactly one is None."""
    normalized = normalize_time_range(value)
    if normalized is None:
        return None, (f"Invalid time range '{value}'. Use one of: {', '.join(TIME_RANGE_OPTIONS)} (or d, w, m, y)")
    return normalized, None


def is_valid_safe_search(value: str) -> bool:
    return value in SAFE_SEARCH_OPTIONS


def non_negative_int(value: str) -> int:
    try:
        number = int(value)
    except (TypeError, ValueError) as exc:
        raise argparse.ArgumentTypeError("must be an integer") from exc
    if number < 0:
        raise argparse.ArgumentTypeError("must be zero or a positive integer")
    return number


def positive_finite_float(value: str) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError) as exc:
        raise argparse.ArgumentTypeError("must be a number") from exc
    if not math.isfinite(number) or number <= 0:
        raise argparse.ArgumentTypeError("must be a finite number greater than zero")
    return number


def bounded_retry_int(value: str) -> int:
    try:
        number = int(value)
    except (TypeError, ValueError) as exc:
        raise argparse.ArgumentTypeError("must be an integer") from exc
    if not 0 <= number <= 5:
        raise argparse.ArgumentTypeError("must be between 0 and 5")
    return number


def parse_engine_command(engine_input: str) -> tuple:
    to_add = []
    to_remove = []
    replacement_list = []
    has_modifiers = False

    engines = []
    for part in engine_input.replace(",", " ").split():
        engines.append(part.strip())

    for engine in engines:
        if engine.startswith("+"):
            to_add.append(engine[1:])
            has_modifiers = True
        elif engine.startswith("-"):
            to_remove.append(engine[1:])
            has_modifiers = True
        else:
            replacement_list.append(engine)

    return to_add, to_remove, replacement_list, has_modifiers


def validate_engines(engines: list[str], searxng_client) -> tuple:
    try:
        available_engines = searxng_client.engines()
        available_engine_names = {engine["name"] for engine in available_engines}
    except Exception as e:
        terminal.error.print(
            f"[red]Error:[/red] Could not fetch available engines from SearXNG instance. "
            f"Please check your SearXNG instance URL and network connection. Error: {escape(str(e))}"
        )
        terminal.error.print("[yellow]Note:[/yellow] Engine validation skipped, using provided engines as-is.")
        return engines, []

    valid_engines = []
    invalid_engines = []

    for engine in engines:
        if engine in available_engine_names:
            valid_engines.append(engine)
        else:
            invalid_engines.append(engine)

    return valid_engines, invalid_engines


def validate_url_handler(url_handler: str) -> bool:
    try:
        command_parts = shlex.split(url_handler)
        if not command_parts:
            return False

        command = command_parts[0]
        return shutil.which(command) is not None
    except (ValueError, IndexError):
        return False


# URL schemes a remote search result may use before searxngr hands it to a
# local URL-handler process. Remote results must never trigger local scheme
# handlers (file:, smb:, x-man-page:, ...) — extend only as a deliberate,
# reviewed policy decision.
ALLOWED_URL_SCHEMES = ("http", "https")


def validate_result_url(url: str) -> bool:
    """Allowlist-check a URL coming from remote search results before it is
    handed to a local URL-handler process."""
    if not url or url.startswith("-"):  # never argv-flag-shaped
        return False
    try:
        scheme = urlparse(url).scheme.lower()
    except ValueError:
        return False
    return scheme in ALLOWED_URL_SCHEMES


def validate_url_syntax(url: str) -> bool:
    """Syntactic check of a SearXNG instance URL (no network I/O).

    Catches typos like "https:/host" or missing scheme at startup instead of
    a confusing connection error at search time. Reachability is NOT checked
    here: probing /search would trigger the instance's full engine fan-out
    on every invocation.
    """
    if not url:
        return False
    try:
        parts = urlparse(url)
    except ValueError:
        return False
    if parts.scheme not in ("http", "https") or not parts.netloc:
        return False
    # A trailing-garbage path like "https:/searxng.home.lan" parses with an
    # empty netloc and the host in the path; reject anything with a path
    # before the authority was found. urlparse cannot distinguish that
    # directly, so require the URL to start with scheme://
    return url.lower().startswith(("http://", "https://"))
