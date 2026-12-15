# Change Log

## 0.10.0

- Basic-auth credentials can be supplied with the `SEARXNG_USERNAME` and
  `SEARXNG_PASSWORD` environment variables, which take precedence over
  `config.ini`; a credential-holding config file that is readable by
  group/others now triggers a `chmod 600` warning. Partial credential pairs and
  credentials sent over plain `http://` to a non-loopback host also warn.
- searxngr now requires Python 3.11.5 or newer; Python 3.10 reached end of life
  in October 2026. uv-managed installs are unaffected.
- Updated locked runtime and development dependencies.
- Fixed interactive pagination skipping a server page after local results were
  exhausted; `--num 0` now displays the returned server-default page instead of
  an empty result slice.
- Shared terminal state now keeps debug toggles live across the CLI, interactive
  prompt, and formatter; URL/config/startup diagnostics route to stderr, and
  `--nocolor` applies to both result and error output.
- Negative result/content counts and non-finite/non-positive timeouts are
  rejected; time-range aliases use one shared normalization path.
- Invalid `config.ini` domain values fall back to defaults with stderr warnings,
  and passive config loading no longer launches the setup wizard when an
  existing file is missing the `[searxngr]` section.
- Result rendering no longer mutates stored engine lists, remote markup is
  rendered literally, URL-expansion redraws keep the selected content limit,
  narrow/optional fields are guarded, and clipboard backend failures are
  reported without ending the interactive session.
- Search and setup-probe HTTP clients have explicit close/context-manager
  lifecycle handling; the CLI registers process-exit cleanup without changing
  retry, request-count, or interactive session behavior.
- Remote-controlled strings in engine diagnostics, `/preferences` tables, the
  interactive JSON peek, rejected-URL messages, and exception text are now
  escaped or printed literally, so a compromised instance cannot inject Rich
  markup or terminal links; engine-validation fallback diagnostics now go to
  stderr instead of stdout.
- `config.ini` values are now read literally without ConfigParser interpolation,
  preserving percent signs in URLs and passwords, and an explicit boolean
  `false` is no longer replaced by a true default.
- Pressing `n` at the final result boundary no longer renders a silently blank
  page when the next server page is empty or all duplicates; the last visible
  window is restored and an end-of-results diagnostic is shown.
- Fixed the interactive result window skipping a server page after a failed
  fetch; the window now moves only when a page arrives.
- Terminal control sequences are stripped from remote engine/category table text
  and engine diagnostics, and result URLs that are not http(s) strings or
  contain control characters are refused before use or opening.
- `--first` and `--lucky` exit nonzero when nothing was opened or there are no
  results; a missing query prints usage to stderr and exits 2.
- `--list-categories` prints tokens accepted by `-c`, conflicting category
  shortcuts are rejected with one consistent message, and a shortcut takes
  precedence over an invalid `-c` value.
- URL-handler and `$EDITOR` commands are split with platform-aware quoting
  (Windows paths with spaces work), a missing handler is reported instead of
  executed, and a malformed handler no longer tracebacks.
- Interactive copy coerces non-string remote payloads instead of ending the
  session; multi-paragraph content is truncated by real word count and empty map
  metadata is no longer rendered as `None`.
- The configuration wizard fails gracefully without interactive input, writes to
  the resolved config path, and unreadable config files are diagnosed
  accurately; `--version` no longer loads the configuration.
- Internal: `pytest.ini` now actually configures pytest; added a mypy gate, a
  local coverage target (`make coverage`), wheel smoke tests in CI, and
  platform-aware command splitting.

## 0.9.1

- Fixed invalid `--safe-search` and `--time-range` values printing an error but
  exiting successfully; the CLI now exits with status code 1 so scripts can
  detect the invalid input.
- Fixed the interactive prompt cursor occasionally appearing at the start of the
  line and overlapping the prompt text; Rich prompt styling is now rendered
  through prompt_toolkit so cursor placement and history handling stay
  synchronized.

## 0.9.0

### Reliability hardening (from wawow830's [wawow830/searxngr](https://github.com/wawow830/searxngr) fork, merged with preserved commit authorship)

- Retry transient transport errors and HTTP 500/502/503/504 with bounded
  backoff: new `--retries` option and `retries` config key (default 2, max 5).
- Encode GET queries and filters correctly, including `&`, `+`, `#`, and
  Unicode.
- Validate response schemas and retain results when some engines fail.
- Deduplicate URLs, stop repeated pages, and bound automatic pagination (max 10
  pages); fetch one server page in JSON mode.
- Keep search diagnostics on stderr so piped `--json` output stays parseable;
  report failed searches with a nonzero exit.
- Skip the interactive prompt when stdin or stdout is not a terminal.
- Preserve earlier pages of results if a later request fails.

### Other changes

- Validate result URLs against an http(s) allowlist before opening them.
- Validate the configured SearXNG instance URL syntax at startup.
- CI runs format, lint, and offline tests on pull requests and `main`, and
  builds a draft GitHub release with artifacts on `v*` version tags.
- Internal: ruff replaces black and flake8; docker-based live integration suite
  (`docker compose --profile integration`); offline suite expanded to 181 tests.

## 0.8.2

- fixed crash in interactive mode when using `c` or `C` commands with
  non-numeric input.
- fixed `m` command triggering a new search instead of returning to the prompt.
- fixed `j` command silently ignoring invalid index input.
- fixed search results reverting to first page when an engine timeout causes a
  re-fetch during paging.

## 0.8.1

- added `--max-content-words` option and `m` interactive prompt to control
  content truncation (0 to disable truncation).
- fixed terminal width when not running in a terminal environment.
- fixed debug option.

## 0.8.0

- updated onboarding experience to required running `searxngr --config` to
  create initial config file.
- updated startup checks to allow searxngr to run without a config file when
  using the `--searxng-url` option.
- fixed issues with running in headless linux environments where `xdg-open` is
  not avialable.
- fixed "Input is not a terminal (fd=0)" error.
- changed invalid url handler from error to warning.
- fixed time conversion has a bug.
- refactored source code structure for maintainability.

## v0.7.0

- added `--secondary-url-handler` option to specify an alternative url handler
  executable to open urls
- fixes error when url handler executable is not found
- added `-q/--query` option as explicit alternative to the default positional
  query
- added `F mode` prompt option to change the safe search filter in the
  interactive console (e.g. `F moderate`)
- added `e engine` prompt option to add or remove engines for the current search
  in the interactive console

## v0.6.0

- added `--list-engines` option to list all the searnxng engines with !bangs
  shortcuts and reliability details
- added `--list-categories` option to list all the searxng categories
- added `C index` prompt option to copy content to clipboard
- fixed lists of items in config to be more resilient to spacing and allow for
  csv style entry
- fixed language setting not applied from config file
- code cleanup, improved type checking, added unit tests

## v0.5.2

- fixes issue where `--json` option would enter interactive console on no
  results.
- output details for unresponsive engines

## v0.5.1

- fixes command injection vulnerability

## v0.5.0

- added configuration options for authenticating to searxng sites using basic
  auth
- improved error handling for config file issues
- fixed issue with missing headers using GET mode

## v0.4.3

- fixed `--url-handler` option

## v0.4.2

- fixed issue when `categories` not set in the configuration file
- fixed handling of empty `categories` and `engines` entries in configuration
  file

## v0.4.1

- fixed issue when searching using multiple categories
- fixed issue with the `--social` category selection option

## v0.4.0

- fixed category shortcut command line option issues and added `--files` and
  `--music` options
- fixed issue where default cateogry selection was peventing engine selection
- output now shows all engines that provided the result, not just the primary
  response
- added `--timeout` command line and configuraiton option
- added `s` prompt option to show the current settings
- added `d` prompt to toggle debug mode
- added `j index` prompt to output the full json of a specfic result
- added `t time-range` prompt to change the search time range (e.g. `t week`)
- added `site:` prompt to change the site filter
- improved prompt handling and error handling

## v0.3.0

- added `n`, `p`, `f` prompt options to fetch the next, prev or first set of
  search results based on the result count size
- added `x` prompt option to toggle url expansion
- interactive console now maintains a history of commands and queries
- added `c index` prompt option to copy url to clipboard
- added `--nocolor` command line option to disable rich color formatted output
  to terminal
- added `--json` command line option to output the query response json and exit
- added `--config` command line option to open configuraiton file in system
  default editor
- added support for `--categories` to get results from multiple sections
- added `-N`, `--news` command line option to only get results from news section
- added `-V`, `--videos` command line option to only get results from videos
  section
- added `-S`, `--social` command line option to only get results from social
  section

## v0.2.3

- updated packaging and build system resolve install issues
- show usage and exit if no search query provided
- improved ssl verification error handling
- strip non printable characters from url

## v0.2.2

- fixed issue `--engines` command line option

## v0.2.1

- fixed missing time option in help output

## v0.2.0

- fixed multi-page queries when `--num N` was greater that the initial result
  size
- added `--np` and `--noprompt` options to just search and exit
- added `-l` `--language` command line options and `language` configuration
  option to set search result language prefernece
- added `-j` `--first` command line option to open the first result and exit
- added `--lucky` command line option to open a random result and exit
- added `week` option to `--time-range` option and enabled `d`, `w`, `m`, `y` as
  short codes
- added `--unsafe` command line option as alternative for `--safe-search none`
- added `--version` command line option
- switch from using requests to httpx
- added default http headers set User Agent
- added `--http-method` command line and `http_method` configuration option to
  use GET of POST for querys
- added `--no-verify-ssl` command line and `no-verify-ssl` configuraiton option
  for sites with self signed ccertificates
- added `--noua` command line option to disable User Agent

## v0.1.0

- Initial release
