#!/bin/bash
# Example secondary URL handler for searxngr: read a search result page in
# the terminal instead of opening a browser.
#
# Requirements:
#   - fetch: https://github.com/scross01/fetch  (`uv tool install github.com/scross01/fetch`)
#   - glow:  https://github.com/charmbracelet/glow  (`brew install glow`)
#   - A secondary handler configured in searxngr, e.g.:
#       secondary_url_handler = /path/to/fetch-glow.sh
#     or per-invocation:
#       searxngr "my search query" --secondary-url-handler /path/to/fetch-glow.sh
#
# searxngr passes the result URL as $1 (http(s)-allowlisted, argv-based);
# this script only fetches and renders it. The handler is a trusted local
# command you choose, so review the tools above before running.
fetch "$1" | glow
