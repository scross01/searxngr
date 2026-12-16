# searxngr

Python CLI for web search via SearXNG instances. Cross-platform, `uv`-managed.

## Non-obvious behavior

- Normal startup is passive: reads the existing config at
  `$XDG_CONFIG_HOME/searxngr/config.ini`; reports missing/invalid setup on
  stderr and exits — never launches a first-run wizard. Run
  `searxngr --config` explicitly to create or edit the config.
- Live tests in `tests/integration/` skip unless `SEARXNG_URL` is set; a plain
  pytest run needs no network, server, or config file.

## Development

- Style: ruff — flake8 rules, import sorting, pyupgrade, `sys.exit()`
  enforcement (PLR1722) — line length 120. Config code raises `ConfigError`;
  it never calls `sys.exit` itself.
- Checks: `make lint`, `make typecheck` (gates), `make test` (offline suite,
  also `uv run --locked pytest`), `make test-integration` (docker stack),
  `make fmt` (ruff format + mdformat).
- When cherry-picking/porting fork commits, preserve original commit authorship.

## Docs

- [ARCHITECTURE.md](ARCHITECTURE.md) — component map, data flow, retry
  semantics, fork heritage (including deliberately excluded features like
  `--fallback-engines`).
- [CONTRIBUTING.md](CONTRIBUTING.md) — setup, build, test commands, PR flow.
