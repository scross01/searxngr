import re
from typing import TYPE_CHECKING, Any

from bs4 import BeautifulSoup, Tag
from rich.markup import escape

from .console import terminal

if TYPE_CHECKING:
    from .client import SearXNGClient


def parse_engine_command(engine_input: str) -> tuple[list[str], list[str], list[str], bool]:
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


def _warn_engine_validation_skipped(error: Exception) -> None:
    terminal.error.print(
        f"[red]Error:[/red] Could not fetch available engines from SearXNG instance. "
        f"Please check your SearXNG instance URL and network connection. Error: {escape(str(error))}"
    )
    terminal.error.print("[yellow]Note:[/yellow] Engine validation skipped, using provided engines as-is.")


def validate_engines(
    engines: list[str], searxng_client: "SearXNGClient", available_names: set[str] | None = None
) -> tuple[list[str], list[str]]:
    if available_names is None:
        try:
            available_names = {engine["name"] for engine in searxng_client.engines()}
        except Exception as e:
            _warn_engine_validation_skipped(e)
            return engines, []

    valid_engines = []
    invalid_engines = []

    for engine in engines:
        if engine in available_names:
            valid_engines.append(engine)
        else:
            invalid_engines.append(engine)

    return valid_engines, invalid_engines


def normalize_category(bang: str) -> str:
    """Map a preferences bang (``!social_media``) to a ``-c`` category token."""
    name = bang.lstrip("!").replace("_", " ")
    return "social+media" if name == "social media" else name


def extract_engines_from_preferences(html_content: str) -> list[dict[str, Any]]:
    """
    Extracts engine information from SearXNG preferences HTML.

    Args:
        html_content (str): HTML content of the preferences page

    Returns:
        list: List of dictionaries containing engine information
    """
    soup = BeautifulSoup(html_content, "html.parser")
    engines = []

    in_engine_group = False
    for row in soup.find_all("tr"):
        if row.th and row.th.get("colspan") == "2":
            in_engine_group = True
            continue

        if not in_engine_group:
            continue

        if row.find("th", class_="name"):
            engine_entry = _extract_engine_info(row)
            if engine_entry:
                engines.append(engine_entry)

    unique_engines = {}
    for engine in engines:
        if engine["name"] not in unique_engines:
            unique_engines[engine["name"]] = engine

    sorted_engines = sorted(unique_engines.values(), key=lambda x: x["name"].lower())

    return sorted_engines


def _extract_engine_info(engine_row: Tag) -> dict[str, Any] | None:
    """Extract engine information from a single engine row."""
    name_element = engine_row.find("th", class_="name")
    if not name_element:
        return None

    label_element = name_element.find("label")
    engine_name = label_element.text.strip() if label_element and label_element.text else ""

    if not engine_name:
        return None

    engine_url = _extract_engine_url(engine_row)
    bangs = _extract_bangs(engine_row)
    categories = _extract_categories(engine_row)
    reliability, errors = _extract_reliability_and_errors(engine_row)

    return {
        "name": engine_name,
        "url": engine_url,
        "bangs": bangs,
        "categories": categories,
        "reliability": reliability,
        "errors": errors,
    }


def _extract_engine_url(engine_row: Tag) -> str:
    """Extract engine URL from tooltip."""
    tooltip = engine_row.find("div", class_="engine-tooltip")
    if not tooltip:
        return ""

    link = tooltip.find("a")
    if not link:
        return ""
    href = link.get("href", "")
    return href if isinstance(href, str) else ""


def _extract_bangs(engine_row: Tag) -> list[str]:
    """Extract bang commands from shortcut column."""
    bangs: list[str] = []
    shortcut_cell = engine_row.find("td", class_="shortcut")
    if not shortcut_cell:
        return bangs

    bang_spans = shortcut_cell.find_all("span", class_="bang")
    for span in bang_spans:
        bang_text = span.text.strip()
        if re.match(r"^![a-zA-Z0-9_]+$", bang_text):
            bangs.append(bang_text)

    return bangs


def _extract_categories(engine_row: Tag) -> list[str]:
    """Extract category bangs from tooltip."""
    categories: list[str] = []
    tooltip = engine_row.find("div", class_="engine-tooltip")
    if not tooltip:
        return categories

    try:
        tooltip_text = tooltip.get_text()
        categories_match = re.search(r"!bang for its categories(.*?)(?=!bang|$)", tooltip_text, re.DOTALL)
        if categories_match:
            categories_section = categories_match.group(1)
            category_matches = re.findall(r"(![a-zA-Z0-9_]+)", categories_section)
            categories = list(set(category_matches))
    except (AttributeError, re.error):
        pass

    return categories


def _extract_reliability_and_errors(engine_row: Tag) -> tuple[str | None, str | None]:
    """Extract reliability score and error messages."""
    reliability = None
    errors = None

    try:
        cells = engine_row.find_all("td")
        if cells:
            reliability_cell = cells[-1]
            reliability_span = reliability_cell.find("span")
            reliability = reliability_span.text.strip() if reliability_span else None

            errors_div = reliability_cell.find("div", class_="engine-tooltip")
            if errors_div:
                paragraphs = errors_div.find_all("p")
                if len(paragraphs) > 1:
                    errors = paragraphs[1].text.strip()
    except (AttributeError, IndexError):
        pass

    return reliability, errors
