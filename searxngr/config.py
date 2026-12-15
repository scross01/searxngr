import configparser
import math
import os
import platform
import shlex
import shutil
import stat
import subprocess
import sys
import textwrap

import httpx
from xdg_base_dirs import xdg_config_home

from .console import terminal
from .constants import (
    CONFIG_FILE,
    ENGINES,
    EXPAND,
    HTTP_METHOD,
    HTTP_TIMEOUT,
    MAX_CONTENT_WORDS,
    RESULT_COUNT,
    RETRIES_DEFAULT,
    RETRIES_MAX,
    SAFE_SEARCH,
    SAMPLE_SEARXNG_URL,
    SEARXNG_CATEGORIES,
    SECONDARY_URL_HANDLER,
    URL_HANDLER,
)
from .validation import is_valid_safe_search, split_command, validate_url_handler

console = terminal.result


def _prompt(message: str) -> str:
    """Read a line from stdin, failing cleanly when no input is available."""
    try:
        return input(message)
    except EOFError:
        terminal.error.print(
            "[red]Error:[/red] No input available. Run `searxngr --config` from an interactive terminal."
        )
        sys.exit(1)
    except KeyboardInterrupt:
        terminal.error.print("\n[yellow]Interrupted.[/yellow]")
        sys.exit(1)


class SearxngrConfig:
    def __init__(
        self,
        config_path: str | None = None,
        config_file: str | None = None,
        skip_config_creation: bool = False,
    ) -> None:
        if config_path:
            self.config_path = config_path
        else:
            self.config_path = os.path.join(xdg_config_home(), "searxngr")

        if config_file:
            self.config_file = config_file
        else:
            self.config_file = os.path.join(self.config_path, CONFIG_FILE)

        self.load_error: str | None = None
        if not os.path.exists(self.config_file):
            if not skip_config_creation:
                self.create_config_file()

        self.load_config()

    def create_config_file(self):
        file = self.config_file
        console.print(f"[dim]creating initial configuration file {file}[/dim]")

        config_dir = os.path.dirname(file)
        if config_dir and not os.path.isdir(config_dir):
            os.makedirs(config_dir)

        searxng_url = _prompt(f"Enter your SearXNG instance URL [{SAMPLE_SEARXNG_URL}]: ")
        if not searxng_url:
            searxng_url = SAMPLE_SEARXNG_URL

        no_verify_ssl = False
        if searxng_url.startswith("https://"):
            no_verify_ssl = _prompt("Disable SSL verification (y/N)? ").strip().lower() == "y"

        valid, message = self.validate_searxng_url(searxng_url, not no_verify_ssl)
        if not valid:
            console.print(f"[red]Error:[/red] {message}")
            console.print("Please check the URL and try again.")
            sys.exit(1)
        else:
            console.print("Connection successful.")

        default_handler = URL_HANDLER.get(platform.system(), "open")

        if validate_url_handler(default_handler):
            console.print(f"Using default URL handler: {default_handler}")
            url_handler = default_handler
        else:
            console.print(f"Default URL handler '{default_handler}' not found.")
            while True:
                url_handler = _prompt("Enter command to open URLs in browser: ").strip()
                if not url_handler:
                    console.print("[red]Error:[/red] Command cannot be empty.")
                    continue
                try:
                    command_parts = split_command(url_handler)
                except ValueError:
                    console.print("[red]Error:[/red] Could not parse the command. Check your quotes.")
                    continue
                command = command_parts[0]
                full_path = shutil.which(command)
                if full_path is None:
                    console.print(f"[red]Error:[/red] Command '{command}' not found. Please enter a valid command.")
                else:
                    if full_path != command:
                        rest = command_parts[1:]
                        if platform.system() == "Windows":
                            url_handler = subprocess.list2cmdline([full_path, *rest])
                        else:
                            url_handler = " ".join([shlex.quote(full_path), *rest])
                    console.print(f"Using URL handler: {url_handler}")
                    break

        no_verify_ssl_line = (
            f"no_verify_ssl = {str(no_verify_ssl).lower()}" if no_verify_ssl else "# no_verify_ssl = false"
        )

        default_config = textwrap.dedent(f"""
            [searxngr]
            searxng_url = {searxng_url}
            # result_count = {RESULT_COUNT}
            # categories = general news social+media
            # safe_search = {SAFE_SEARCH}
            # engines = google duckduckgo brave
            # expand = false
            # language = en
            # http_method = {HTTP_METHOD}
            # timeout = {HTTP_TIMEOUT}
            # retries = {RETRIES_DEFAULT}
            {no_verify_ssl_line}
            # no_user_agent = false
            # no_color = false
            # max_content_words = {MAX_CONTENT_WORDS}
            url_handler = {url_handler}
            # secondary_url_handler =
        """).split("\n", 1)[1:][0]

        try:
            with open(file, "w", encoding="utf-8") as f:
                f.write(default_config)
        except OSError as e:
            console.print(f"[red]Error:[/red] Could not write config file: {e}")
            sys.exit(1)

        console.print("Initial settings created. Run 'searxngr --config' again to edit all settings.")
        sys.exit(0)

    def validate_searxng_url(self, url: str, verify_ssl: bool) -> tuple[bool, str]:
        try:
            with httpx.Client(verify=verify_ssl, timeout=10) as client:
                response = client.get(f"{url.rstrip('/')}/search?q=test&format=json")
                response.raise_for_status()
                response.json()
            return (True, "")
        except httpx.ConnectError as ce:
            return (False, f"Could not connect to {url}. {ce}")
        except httpx.TimeoutException as te:
            return (False, f"Connection to {url} timed out. {te}")
        except httpx.HTTPStatusError as he:
            return (
                False,
                f"Invalid response from {url} (HTTP {he.response.status_code}). {he}",
            )
        except Exception as e:
            return (False, f"Unable to access JSON API for {url}. {e}")

    def _get_config_value(self, parser: configparser.ConfigParser, key: str, default, convert):
        if "searxngr" not in parser or key not in parser["searxngr"]:
            return default
        try:
            return convert(parser["searxngr"][key])
        except (ValueError, KeyError) as ve:
            terminal.error.print(
                f'[red]Error:[/red] unable to set value for "{key}", using default setting "{default}". [dim]{ve}[/dim]'
            )
            return default

    def get_config_str(self, parser: configparser.ConfigParser, key: str, default: str | None) -> str | None:
        return self._get_config_value(parser, key, default, str)

    def get_config_int(self, parser: configparser.ConfigParser, key: str, default: int) -> int:
        return self._get_config_value(parser, key, default, int)

    def get_config_float(self, parser: configparser.ConfigParser, key: str, default: float) -> float:
        return self._get_config_value(parser, key, default, float)

    def get_config_bool(self, parser: configparser.ConfigParser, key: str, default: bool) -> bool:
        return self._get_config_value(parser, key, default, self._to_bool)

    def get_config_list(
        self, parser: configparser.ConfigParser, key: str, default: list[str] | None
    ) -> list[str] | None:
        return self._get_config_value(parser, key, default, self._to_list)

    @staticmethod
    def _to_bool(value: str) -> bool:
        lowered = value.strip().lower()
        if lowered not in configparser.ConfigParser.BOOLEAN_STATES:
            raise ValueError(f"Not a boolean: {value}")
        return configparser.ConfigParser.BOOLEAN_STATES[lowered]

    @staticmethod
    def _to_list(value: str) -> list[str] | None:
        if "," in value:
            entry = [e.strip() for e in value.strip().split(",")]
        else:
            entry = [e.strip() for e in value.strip().split()]
        return entry or None

    @classmethod
    def validate_category(cls, category: str) -> bool:
        if category not in SEARXNG_CATEGORIES:
            terminal.error.print(
                f"[red]Error:[/red] Invalid category '{category}'. "
                f"Supported categories are: {', '.join(SEARXNG_CATEGORIES)}"
            )
            return False
        return True

    def _warn_on_insecure_config_permissions(self, parser: configparser.ConfigParser) -> None:
        """Warn when the config file is writable by others or leaks credentials."""
        try:
            mode = os.stat(self.config_file).st_mode
        except OSError:
            return
        if mode & (stat.S_IWGRP | stat.S_IWOTH):
            terminal.error.print(
                "[yellow]Warning:[/yellow] Config file is writable by group/others: "
                f"{self.config_file}. Another user could change your URL handler or credentials. "
                f"Consider: chmod 600 {self.config_file}"
            )
            return
        has_credentials = "searxngr" in parser and bool(
            parser["searxngr"].get("searxng_username") or parser["searxngr"].get("searxng_password")
        )
        if has_credentials and mode & (stat.S_IRGRP | stat.S_IROTH):
            terminal.error.print(
                "[yellow]Warning:[/yellow] Config file is readable by group/others: "
                f"{self.config_file}. Consider: chmod 600 {self.config_file}"
            )

    def load_config(self) -> None:
        parser = configparser.ConfigParser(interpolation=None)

        if os.path.exists(self.config_file):
            try:
                with open(self.config_file, encoding="utf-8") as stream:
                    parser.read_file(stream)
            except (configparser.Error, UnicodeDecodeError, OSError) as exc:
                self.load_error = f"Could not read configuration file {self.config_file}: {exc}"
                parser = configparser.ConfigParser(interpolation=None)
            if "searxngr" not in parser:
                self.load_error = self.load_error or (
                    f"Configuration file {self.config_file} is missing the [searxngr] section."
                )

        self.searxng_url = self.get_config_str(parser, "searxng_url", None)
        self.searxng_username = os.environ.get("SEARXNG_USERNAME") or self.get_config_str(
            parser, "searxng_username", None
        )
        self.searxng_password = os.environ.get("SEARXNG_PASSWORD") or self.get_config_str(
            parser, "searxng_password", None
        )
        self._warn_on_insecure_config_permissions(parser)
        self.result_count = self.get_config_int(parser, "result_count", RESULT_COUNT)
        self.safe_search = self.get_config_str(parser, "safe_search", SAFE_SEARCH)
        self.categories = self.get_config_list(parser, "categories", None)
        self.engines = self.get_config_list(parser, "engines", ENGINES)
        self.expand = self.get_config_bool(parser, "expand", EXPAND)
        self.language = self.get_config_str(parser, "language", None)
        self.url_handler = self.get_config_str(parser, "url_handler", URL_HANDLER.get(platform.system()))
        if not self.url_handler:
            self.url_handler = URL_HANDLER.get(platform.system(), "")
        self.secondary_url_handler = self.get_config_str(parser, "secondary_url_handler", SECONDARY_URL_HANDLER)
        self.debug = self.get_config_bool(parser, "debug", False)
        self.http_method = self.get_config_str(parser, "http_method", HTTP_METHOD)
        self.http_timeout = self.get_config_float(parser, "timeout", HTTP_TIMEOUT)
        self.retries = self.get_config_int(parser, "retries", RETRIES_DEFAULT)
        self.no_user_agent = self.get_config_bool(parser, "no_user_agent", False)
        self.no_verify_ssl = self.get_config_bool(parser, "no_verify_ssl", False)
        self.no_color = self.get_config_bool(parser, "no_color", False)
        self.max_content_words = self.get_config_int(parser, "max_content_words", MAX_CONTENT_WORDS)

        if not isinstance(self.result_count, int) or self.result_count < 0:
            terminal.error.print(
                f"[yellow]Warning:[/yellow] Invalid result_count in configuration; using default {RESULT_COUNT}."
            )
            self.result_count = RESULT_COUNT
        if not isinstance(self.max_content_words, int) or self.max_content_words < 0:
            terminal.error.print(
                f"[yellow]Warning:[/yellow] Invalid max_content_words in configuration; using default {MAX_CONTENT_WORDS}."
            )
            self.max_content_words = MAX_CONTENT_WORDS
        if (
            not isinstance(self.http_timeout, (int, float))
            or not math.isfinite(self.http_timeout)
            or self.http_timeout <= 0
        ):
            terminal.error.print(
                f"[yellow]Warning:[/yellow] Invalid timeout in configuration; using default {HTTP_TIMEOUT}."
            )
            self.http_timeout = HTTP_TIMEOUT
        http_method = (self.http_method or "").upper()
        if http_method not in ("GET", "POST"):
            terminal.error.print(
                f"[yellow]Warning:[/yellow] Invalid http_method in configuration; using default {HTTP_METHOD}."
            )
            self.http_method = HTTP_METHOD
        else:
            self.http_method = http_method
        if not isinstance(self.retries, int) or not 0 <= self.retries <= RETRIES_MAX:
            terminal.error.print(
                f"[yellow]Warning:[/yellow] Invalid retries in configuration; using default {RETRIES_DEFAULT}."
            )
            self.retries = RETRIES_DEFAULT
        if not is_valid_safe_search(self.safe_search or ""):
            terminal.error.print(
                f"[yellow]Warning:[/yellow] Invalid safe_search in configuration; using default {SAFE_SEARCH}."
            )
            self.safe_search = SAFE_SEARCH
