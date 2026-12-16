import subprocess

from rich.markup import escape

from .console import terminal
from .validation import split_command, validate_result_url


def open_url(url: str, url_handler: str) -> bool:
    if not validate_result_url(url):
        terminal.error.print(f"[red]Error:[/red] Refusing to open non-http(s) URL: {escape(str(url))}")
        return False
    if not url_handler or not url_handler.strip():
        terminal.error.print(
            "[red]Error:[/red] No URL handler configured. Set url_handler in config.ini or --url-handler."
        )
        return False
    try:
        command = split_command(url_handler)
        command.append(url)
        subprocess.run(command, check=True)
        return True
    except FileNotFoundError:
        terminal.error.print(
            f"[yellow]Warning:[/yellow] URL handler '{escape(url_handler)}' not found, "
            "update configuration or set --url-handler"
        )
        return False
    except ValueError:
        terminal.error.print(f"[red]Error:[/red] Invalid URL handler command: {escape(url_handler)}")
        return False
    except OSError as e:
        terminal.error.print(f"[red]Error opening URL:[/red] {escape(str(e))}")
        return False
    except subprocess.CalledProcessError as e:
        terminal.error.print(f"[red]Error opening URL:[/red] {escape(str(e))}")
        return False
