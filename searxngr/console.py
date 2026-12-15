from getpass import getpass
from typing import Any

from prompt_toolkit import ANSI, PromptSession
from prompt_toolkit.history import InMemoryHistory
from rich.console import Console
from rich.text import Text


# This allows the prompt to accept up/down arrows for history navigation
# based on https://github.com/Textualize/rich/issues/262#issuecomment-2546430217
class InteractiveConsole(Console):
    def __init__(self, history: str | list[str] | None = None, *args: Any, **kwargs: Any) -> None:
        self._history = InMemoryHistory(history)
        self._session: PromptSession | None = None
        super().__init__(*args, **kwargs)

    @property
    def session(self) -> PromptSession:
        """Lazy-load the PromptSession only when needed for interactive input."""
        if self._session is None:
            self._session = PromptSession(history=self._history)
        return self._session

    def seed_history(self, values: list[str]) -> None:
        self._history = InMemoryHistory(values)
        self._session = None

    def input(
        self,
        prompt: str | Text = "",
        markup: bool = True,
        emoji: bool = True,
        password: bool = False,
        stream: Any | None = None,
    ) -> str:
        message: Any = ""
        if prompt:
            if password or stream:
                self.print(prompt, markup=markup, emoji=emoji, end="")
            else:
                with self.capture() as capture:
                    self.print(prompt, markup=markup, emoji=emoji, end="")
                message = ANSI(capture.get())

        if password:
            result = getpass("", stream=stream)
        elif stream:
            result = stream.readline()
        else:
            result = self.session.prompt(message)
        return result


class TerminalState:
    def __init__(self) -> None:
        self.result = InteractiveConsole()
        self.error = Console(stderr=True)
        self.debug = False

    def configure(
        self,
        *,
        history: list[str] | None = None,
        no_color: bool = False,
        debug: bool | None = None,
    ) -> None:
        if history is not None:
            self.result.seed_history(history)
        if no_color:
            self.result.no_color = True
            self.error.no_color = True
        if debug is not None:
            self.debug = debug

    def toggle_debug(self) -> bool:
        self.debug = not self.debug
        return self.debug


# C0 controls except tab/newline, plus DEL and C1 controls.
_UNSAFE_CONTROLS = ({c for c in range(0x20)} - {0x09, 0x0A}) | set(range(0x7F, 0xA0))


def clean_text(value: object) -> str:
    """Strip terminal control characters from remote text (keep tab/newline)."""
    return str(value).translate({c: None for c in _UNSAFE_CONTROLS})


terminal = TerminalState()
