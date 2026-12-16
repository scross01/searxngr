"""Characterization tests for the SearXNG preferences HTML parser.

These pin today's behavior of ``extract_engines_from_preferences`` so a
SearXNG markup/selector change turns into a red test instead of a silently
empty engine list.
"""

from searxngr.engines import extract_engines_from_preferences, normalize_category

# One category header followed by engine rows. Exactly one ``pref-group``
# header: the parser uses ``find_next_siblings("tr")``, which consumes every
# following row, so a second header would double-attribute engines.
# Names are mixed case ("Zeta" vs "alpha") so the sort test can tell a
# case-insensitive sort from a case-sensitive one.
PREFERENCES_HTML = """
<table>
  <tr class="pref-group"><th colspan="2">General</th></tr>
  <tr>
    <th class="name"><label>Zeta</label></th>
    <td class="shortcut"><span class="bang">!ze</span></td>
    <td>
      <span>100</span>
      <div class="engine-tooltip">
        <a href="https://zeta.example">https://zeta.example</a>
        <p>!bang for its categories !general !news</p>
      </div>
    </td>
  </tr>
  <tr>
    <th class="name"><label>alpha</label></th>
    <td class="shortcut"><span class="bang">!al</span><span class="bang">!alpha</span></td>
    <td>
      <span>50</span>
      <div class="engine-tooltip">
        <a href="https://alpha.example">https://alpha.example</a>
        <p>!bang for its categories !general</p>
        <p>timeout error</p>
      </div>
    </td>
  </tr>
  <tr>
    <th class="name"><label>Zeta</label></th>
    <td class="shortcut"><span class="bang">!dupe</span></td>
    <td>
      <span>0</span>
      <div class="engine-tooltip">
        <a href="https://dupe.example">https://dupe.example</a>
        <p>!bang for its categories !images</p>
      </div>
    </td>
  </tr>
  <tr>
    <td>malformed row without a name</td>
  </tr>
</table>
"""


def _by_name():
    return {engine["name"]: engine for engine in extract_engines_from_preferences(PREFERENCES_HTML)}


def test_extracts_fields():
    engines = _by_name()

    alpha = engines["alpha"]
    assert alpha["url"] == "https://alpha.example"
    assert alpha["bangs"] == ["!al", "!alpha"]
    assert alpha["reliability"] == "50"
    assert alpha["errors"] == "timeout error"
    # _extract_categories returns list(set(...)), so order is not stable.
    assert sorted(alpha["categories"]) == ["!general"]

    zeta = engines["Zeta"]
    assert zeta["url"] == "https://zeta.example"
    assert zeta["bangs"] == ["!ze"]
    assert zeta["reliability"] == "100"
    assert zeta["errors"] is None
    assert sorted(zeta["categories"]) == ["!general", "!news"]


def test_deduplicates_by_name():
    result = extract_engines_from_preferences(PREFERENCES_HTML)

    assert len(result) == 2
    zetas = [engine for engine in result if engine["name"] == "Zeta"]
    assert len(zetas) == 1
    # The first occurrence wins; the duplicate row's values are discarded.
    assert zetas[0]["url"] == "https://zeta.example"
    assert zetas[0]["bangs"] == ["!ze"]


def test_sorted_case_insensitively():
    names = [engine["name"] for engine in extract_engines_from_preferences(PREFERENCES_HTML)]

    assert names == ["alpha", "Zeta"]
    # Distinguish from a case-sensitive sort, which would put "Zeta" first.
    assert sorted(names) == ["Zeta", "alpha"]


def test_skips_malformed_rows():
    result = extract_engines_from_preferences(PREFERENCES_HTML)

    assert all(engine["name"] for engine in result)
    assert [engine["name"] for engine in result] == ["alpha", "Zeta"]


def test_empty_html_returns_empty_list():
    assert extract_engines_from_preferences("") == []


def test_extracts_engines_without_group_header():
    """SearXNG omits pref-group rows when a category has only one group."""
    html = PREFERENCES_HTML.replace('<tr class="pref-group"><th colspan="2">General</th></tr>', "")
    assert [engine["name"] for engine in extract_engines_from_preferences(html)] == ["alpha", "Zeta"]


def test_normalize_category():
    assert normalize_category("!general") == "general"
    assert normalize_category("!social_media") == "social+media"
    assert normalize_category("!it") == "it"
    assert normalize_category("!unknown_cat") == "unknown cat"
