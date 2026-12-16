import argparse
import math
import platform
import shlex
import shutil
from urllib.parse import urlparse

from .constants import RETRIES_MAX, SAFE_SEARCH_OPTIONS, TIME_RANGE_OPTIONS, TIME_RANGE_SHORT_TO_LONG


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
    if not 0 <= number <= RETRIES_MAX:
        raise argparse.ArgumentTypeError(f"must be between 0 and {RETRIES_MAX}")
    return number


def split_command(command: str) -> list[str]:
    """Split a configured command line, honoring the host platform's quoting."""
    if not command:
        return []
    posix = platform.system() != "Windows"
    parts = shlex.split(command, posix=posix)
    if not posix:
        # posix=False keeps surrounding quotes; strip one matching pair.
        parts = [part[1:-1] if len(part) >= 2 and part[0] == part[-1] and part[0] in "\"'" else part for part in parts]
    return parts


def validate_url_handler(url_handler: str) -> bool:
    try:
        command_parts = split_command(url_handler)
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
    if not isinstance(url, str) or not url or url.startswith("-"):  # never argv-flag-shaped
        return False
    if any(ord(char) < 0x20 or 0x7F <= ord(char) <= 0x9F for char in url):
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
        parts.port  # raises ValueError for malformed or out-of-range ports
    except ValueError:
        return False
    if parts.scheme not in ("http", "https") or not parts.netloc:
        return False
    # A trailing-garbage path like "https:/searxng.home.lan" parses with an
    # empty netloc and the host in the path; reject anything with a path
    # before the authority was found. urlparse cannot distinguish that
    # directly, so require the URL to start with scheme://
    return url.lower().startswith(("http://", "https://"))
