# searxngr

SearXNG from the command line, inspired by `ddgr` and `googler`.

![demo](demo/demo.gif)

`searxngr` is a command-line interface (CLI) tool that allows you to perform web
searches using [SearXNG](https://github.com/searxng/searxng) instances directly
from your terminal. It provides rich-formatted search results with support for
various search categories and advanced filtering options.

## Key Features

- 💻 **Terminal-based interface** with colorized output
- 🚂 **Search engines selection** (bing, duckduckgo, google, etc)
- 📰 Support for **search categories** (general, news, images, videos, science,
  etc.)
- 👷 **Safe search filtering** (none, moderate, strict)
- 📅 **Time-range filtering** (day, week, month, year)
- 👨‍💻 **JSON output** option for scripting
- ⚙️ **Guided configuration** with explicit `--config` setup; normal startup is
  passive
- 🐧 **Cross-platform** support (macOS, Linux, Windows)

## Installation

The `uv`-based installation methods below require the
[`uv`](https://docs.astral.sh/uv/getting-started/installation/) package manager.

### Homebrew (macOS / Linux)

```shell
brew tap scross01/tools
brew install searxngr
```

### PyPI (once published)

The package is not yet on PyPI; use Homebrew or the git install below until the
first release. Once published, run the release without installing:

```shell
uvx searxngr
```

or install it persistently:

```shell
uv tool install searxngr
```

### uv from Git

To try it without installing (runs from the repo's default branch; add `@v0.9.1`
to pin a release tag - see the releases page for the newest tag):

```shell
uvx git+https://github.com/scross01/searxngr
```

To install (recommended for regular and interactive use):

```shell
uv tool install https://github.com/scross01/searxngr.git
```

To install from source

```shell
git clone https://github.com/scross01/searxngr.git
cd searxngr
uv venv && source .venv/bin/activate # (optional)
uv sync
uv tool install .
```

## Contributing

Development setup, building, and running the tests (including the docker
integration suite) are documented in [CONTRIBUTING.md](CONTRIBUTING.md).
Contributions are accepted through pull requests.

## Configuration

The `searxngr` configuration is stored in
`$XDG_CONFIG_HOME/searxngr/config.ini`. When `XDG_CONFIG_HOME` is not set (or is
not an absolute path) the XDG default `~/.config/searxngr/config.ini` is used on
every platform, including Windows (`%USERPROFILE%\.config`); set
`XDG_CONFIG_HOME` to override it.

### First-Time Setup

On first run, if no configuration exists, `searxngr` will show an error with
guidance:

```shell
$ searxngr "search query"
Error: No SearXNG instance URL set. Use --searxng-url or run `searxngr --config`
Run `searxngr --help` for more options
```

To set up configuration, run `searxngr --config`:

```shell
$ searxngr --config
creating initial configuration file /root/.config/searxngr/config.ini
Enter your SearXNG instance URL [https://searxng.example.com]: https://searxng.example.com
Disable SSL verification (y/N)? y
Connection successful.
Using default URL handler: open
Initial settings created. Run 'searxngr --config' again to edit all settings.
```

The URL handler line shows the platform default (`open` on macOS, `xdg-open` on
Linux, `explorer` on Windows); if it is not installed, `searxngr` prompts for a
command instead.

The setup will:

1. Prompt for your SearXNG instance URL
1. If using HTTPS, ask whether to disable SSL verification
1. Validate that the instance is reachable
1. Detect the platform URL handler, prompting for one if it is missing
1. Create the configuration file
1. Show the location and how to edit settings later

### Configuration File

```ini
[searxngr]
searxng_url = https://searxng.example.com
# result_count = 10
# categories = general news social+media
# safe_search = strict
# engines = google duckduckgo brave
# expand = false
# language = en
# http_method = GET
# timeout = 30.0
# retries = 2
# no_verify_ssl = false
# no_user_agent = false
# no_color = false
# max_content_words = 128
# debug = false
# url_handler = open
# secondary_url_handler =
```

### Configuration options

- `searxng_url` - set the URL of your SearXNG instance.
- `searxng_username` - username for basic auth. Optional
- `searxng_password` - password for basic auth. Optional
- `result_count` - the number of results to output per page on the terminal.
  Default is `10`.
- `categories` - the categories to use for the search. Options include `news`,
  `videos`, `images`, `music`, `map`, `science`, `it`, `files`, `social+media`.
  Uses `general` search if not set.
- `safe_search` - set the safe search level to `none`, `moderate`, or `strict`.
  Defaults to `strict` and is sent with search requests.
- `engines` - use the specified engines for the search. Uses server default if
  not set.
- `expand` - show the result URL in the results list. Default is `false`.
- `language` - set the search language, e.g. `en`, `en-CA`, `fr`, `es`, `de`,
  etc.
- `http_method` - use either `GET` or `POST` requests to the SearXNG API.
  Default is `GET`
- `timeout` - HTTP timeout in seconds per attempt. Default is `30`.
- `retries` - Retry transient transport or HTTP 500/502/503/504 failures, with
  backoff. Default is `2`; use `0` to disable (maximum `5`).
- `no_verify_ssl` - disable SSL verification if you are hosting SearXNG with
  self-signed certificated. Default is `false`.
- `no_user_agent` - Clear the user agent. Default is `false`.
- `no_color` - disable color terminal output. Default is `false`.
- `url_handler` - command to open URLs in the browser. Default varies by
  platform (`open` on macOS, `xdg-open` on Linux, `explorer` on Windows).
- `secondary_url_handler` - alternative command to open URLs using secondary
  handler. Falls back to `url_handler` if not set. Useful for different browsers
  or command-line tools.
- `max_content_words` - maximum number of words to show per result content
  before truncating. Default is `128`; use `0` to disable truncation.
- `debug` - show verbose diagnostic output. Default is `false`; the same is
  available per run with `-d`/`--debug` or the interactive `d` command.

### Credentials

Credentials may also be supplied via the `SEARXNG_USERNAME` and
`SEARXNG_PASSWORD` environment variables, which take precedence over
`config.ini`. This is the recommended way to supply credentials in Docker or
scripts. If the configuration file holds credentials and is readable by group or
others, `searxngr` prints a warning with the `chmod 600` fix. It also warns when
only one of the credential pair is set (basic auth needs both) and when
credentials would be sent over plain `http://` to a non-loopback host.

## Usage

### Basic Usage

To start the interactive search console using the configured settings:

```shell
searxngr why is the sky blue
```

In the interactive console, `n`, `p`, and `f` move to the next, previous, and
first result pages. `-n 0` requests one server-default result page; searxngr
displays that returned page instead of slicing it to zero rows, and interactive
`n` then requests the following server page. `c` and `C` copy URLs or result
content; if no clipboard backend is available, searxngr reports an error and
keeps the interactive session active.

### Console output without interactive mode and configuration file

You can use `searxngr` without a configuration file by specifying the SearXNG
instance URL directly. To display search results to the console without entering
the interactive prompt use the `--np` (or `--noprompt`) flag, and the `-x` (or
`--expand`) to include search result URL.

```shell
searxngr --searxng-url https://searxng.example.com --noprompt --expand "search query"
```

This is useful for one-off searches without setting up configuration and
scripted automation where you want to pass the instance URL dynamically and
return the results to integrate `searxngr` into pipelines or other commands

### Scripting

```shell
searxngr --json 'C++ & C# differences' > results.json
```

JSON mode returns one server page; `-n`/pagination options control text display
and do not aggregate multiple JSON pages (there is no JSON page cursor). Search
diagnostics go to stderr; a failed search with no results exits nonzero, while a
successful search with no matches returns `[]`. Partial results are retained
when other engines fail. Interactive prompting is disabled when stdin or stdout
is not a terminal (or pass `--np`).

A reachable SearXNG server with JSON output enabled is still required. Enable
multiple working engines on that server so one blocked engine does not disable
all searches; the CLI does not bypass CAPTCHAs or change servers automatically.

Warnings and errors are written to stderr while result tables and JSON remain on
stdout. Use `--nocolor` or set `NO_COLOR` to disable color in both result and
diagnostic output. Zero counts remain valid for server-default pages and
untruncated content; negative counts and invalid timeouts are rejected, while
invalid `config.ini` values fall back to built-in defaults with a warning.

```shell
searxngr --json --retries 2 'search query'
```

### Options

Command line options can be used to modify the output and override the
configuration defaults.

```txt
usage: searxngr [-h] [-q QUERY] [--searxng-url SEARXNG_URL]
                [-c [CATEGORY ...]] [--config] [-d] [-e [ENGINE ...]] [-x]
                [-j] [--http-method METHOD] [--timeout SECONDS]
                [--retries RETRIES] [--json] [-l LANGUAGE] [--list-categories]
                [--list-engines] [--lucky] [--no-verify-ssl] [--nocolor]
                [--np] [--noua] [-n N] [--safe-search FILTER] [-w SITE]
                [-t TIME_RANGE] [--unsafe] [--url-handler UTIL]
                [--secondary-url-handler UTIL] [-v] [-F] [-M] [-N] [-S] [-V]
                [-m N]
                [QUERY ...]

Perform a search using SearXNG

positional arguments:
  QUERY                 search query (optional if -q/--query is used)

options:
  -h, --help            show this help message and exit
  -q QUERY, --query QUERY
                        explicit search query (alternative to positional
                        query)
  --searxng-url SEARXNG_URL
                        SearXNG instance URL (default: NOT SET)
  -c [CATEGORY ...], --categories [CATEGORY ...]
                        list of categories to search in: general, news,
                        videos, images, music, map, science, it, files,
                        social+media (default: None)
  --config              open the default configuration file using system text
                        editor
  -d, --debug           show debug output
  -e [ENGINE ...], --engines [ENGINE ...]
                        list of engines to use for the search (default: NOT
                        SET)
  -x, --expand          Show complete url in search results
  -j, --first           open the first result in web browser and exit
  --http-method METHOD  HTTP method to use for search requests. GET or POST
                        (default: GET)
  --timeout SECONDS     HTTP request timeout in seconds (default: 30.0)
  --retries RETRIES     retries per request for transient transport/5xx
                        failures (default: 2)
  --json                output one server page of search results in JSON
                        format and exit (pagination options do not aggregate
                        multiple JSON pages)
  -l LANGUAGE, --language LANGUAGE
                        search results in a specific language (e.g., 'en',
                        'de', 'fr')
  --list-categories     list available categories
  --list-engines        list available engines
  --lucky               opens a random result in web browser and exit
  --no-verify-ssl       do not verify SSL certificates of server (not
                        recommended)
  --nocolor             disable colored output
  --np, --noprompt      just search and exit, do not prompt
  --noua                disable user agent
  -n N, --num N         show N results per page in text mode (default: 10);
                        N=0 uses the servers default per page; --json always
                        returns one server page
  --safe-search FILTER  Filter results for safe search. Use 'none',
                        'moderate', or 'strict' (default: strict)
  -w SITE, --site SITE  search sites using site: operator
  -t TIME_RANGE, --time-range TIME_RANGE
                        search results within a specific time range (day,
                        week, month, year)
  --unsafe              allow unsafe search results (same as --safe-search
                        none)
  --url-handler UTIL    Command to open URLs in the browser (default: open)
  --secondary-url-handler UTIL
                        Command to open URLs using secondary handler (default:
                        not set)
  -v, --version         show program's version number and exit
  -F, --files           show results from files section. (same as --categories
                        files)
  -M, --music           show results from music section. (same as --categories
                        music)
  -N, --news            show results from news section. (same as --categories
                        news)
  -S, --social          show results from social media section. (same as
                        --categories social+media)
  -V, --videos          show results from videos section. (same as
                        --categories videos)
  -m N, --max-content-words N
                        maximum number of words to display in result content
                        before truncating (default: 128); N=0 disables
                        truncation
```

### Listing Available Engines and Categories

You can view the available search engines and categories supported by your
SearXNG instance using the following options:

```shell
# List all available search engines
searxngr --list-engines

# List all available search categories
searxngr --list-categories
```

These options fetch the current list of engines and categories directly from
your configured SearXNG instance and display them in a formatted table. The
engine listing includes the engine name, URL, supported bang commands,
categories, and reliability score. The category listing shows each category
along with the engines that support it.

## Query Input Options

`searxngr` provides flexible ways to specify your search query to handle various
use cases and avoid argument parsing conflicts.

### Positional Query (Traditional)

The traditional approach uses positional arguments:

```shell
searxngr "search query here"
searxngr search query here
```

### Explicit Query Option (-q/--query)

The `-q/--query` option provides an explicit way to specify your search query:

```shell
searxngr -q "search query here"
searxngr --query "search query here"
```

### When to Use -q/--query

The `-q/--query` option is particularly useful in the following scenarios:

1. **Multiple options that might consume arguments**:

   ```shell
   # Problem: -e might consume "my query" as its value
   searxngr -e brave "my query"

   # Solution: Use -q to explicitly specify the query
   searxngr -e brave -q "my query"
   ```

1. **Scripting and automation** where explicit argument handling is preferred:

   ```shell
   # Script-friendly approach
   searxngr -q "$SEARCH_QUERY" -e "$ENGINES"
   ```

1. **Complex queries with special characters** that might be misinterpreted by
   the shell:

   ```shell
   searxngr -q "search with 'quotes' and $variables"
   ```

### Query Priority

When both positional arguments and `-q/--query` are provided, the `-q/--query`
option takes precedence:

```shell
# "explicit query" will be used, not "positional query"
searxngr "positional query" -q "explicit query"
```

## Interactive Console Engine Management

When you run `searxngr` without the `--noprompt` flag, you enter an interactive
console where you can dynamically change search engines during your session.

In the interactive prompt:

| Command               | Action                                                            |
| --------------------- | ----------------------------------------------------------------- |
| `<query>`             | start a new search                                                |
| `n` / `p` / `f`       | next / previous / first result page                               |
| `1`, `2`, ...         | open that result in the primary URL handler                       |
| `o N`                 | open result N with the secondary handler                          |
| `c N` / `C N`         | copy result N's URL / content to the clipboard                    |
| `t <range>`           | set the time range (`day`, `week`, `month`, `year`, or `d/w/m/y`) |
| `F <filter>`          | set safe search (`none`, `moderate`, `strict`)                    |
| `site:<domain>`       | filter results to a site                                          |
| `e ...`               | manage engines (`e google`, `e +bing`, `e -yahoo`)                |
| `x`                   | toggle expanded result URLs                                       |
| `s`                   | show the current settings                                         |
| `m <words>`           | set the content truncation limit (`m 0` disables)                 |
| `d`                   | toggle debug output                                               |
| `j N`                 | show result N as JSON                                             |
| `?`                   | show the in-prompt help                                           |
| `q` / `quit` / `exit` | leave the prompt                                                  |

### Engine Management Commands

Use the `e` command followed by engine names to modify your search engine
selection:

#### Basic Engine Replacement

```shell
# Replace current engines with specific ones
e duckduckgo google brave

# Add engines to current selection
e +bing +yahoo

# Remove engines from current selection
e -bing -yahoo
```

## Secondary URL Handler

The `--secondary-url-handler` option allows you to configure an alternative
method for opening URLs alongside the default handler. This can be useful for
having the option to open a link in an alternative browser, or using a
command-line tool to fetch content and formate output to the console.

```ini
[searxngr]
searxng_url = https://searxng.example.com
url_handler = open                    # System default browser
secondary_url_handler = firefox       # Firefox browser
```

Usage:

- Regular number input (1, 2, 3...) opens in default browser
- `o 1`, `o 2`, `o 3...` opens in secondary browser (Firefox)

### Example for formatted text output in the console

The following example shows how to read a result page in the terminal instead of
opening a browser, using
[github.com/scross01/fetch](https://github.com/scross01/fetch) and
[glow](https://github.com/charmbracelet/glow). The maintained, versioned script
is [examples/fetch-glow.sh](examples/fetch-glow.sh); it requires `fetch`
(`uv tool install github.com/scross01/fetch`) and `glow` (`brew install glow`),
and is already executable — point searxngr at it with `--secondary-url-handler`,
then use `o 1`, `o 2`, … in the interactive prompt:

```shell
searxngr "my search query" --secondary-url-handler /path/to/fetch-glow.sh
```

The handler is a trusted local command you configure yourself; searxngr only
passes allowlisted http(s) result URLs to it as argv (it does not fetch URLs
itself), so review any handler script before running it.

## Troubleshooting

**Error:: Client error '429 Too Many Requests' for url
'<https://searxng.example.com>'**

The SearXNG server is limiting access to the search API. On your instance,
disable the limiter (or raise its limits) in `searxng/settings.yml`
(`server.limiter: false`) and, when the limiter is enabled, tune its rules in
`searxng/limiter.toml`.

**Error: Could not decode JSON response.**

The SearXNG instance may be returning the results in html format. On the SearXNG
servers you need to modify the supported search formats to include json in
`searxng/settings.yml`.

```yaml
search:
  formats:
    - html
    - json
```
