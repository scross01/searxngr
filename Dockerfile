FROM python:3-slim-bookworm

WORKDIR /app

RUN pip install uv

RUN apt-get update && apt-get install -y --no-install-recommends vim-tiny && rm -rf /var/lib/apt/lists/*

# One environment: the project venv that `uv sync` creates. Put it on PATH so
# the console script, `python -m pytest`, and the integration profile all use
# the same interpreter instead of mixing venv and system site-packages.
COPY pyproject.toml pytest.ini uv.lock ./
RUN uv sync --no-install-project
ENV PATH="/app/.venv/bin:$PATH" VIRTUAL_ENV="/app/.venv"

# LICENSE is required by the package metadata (`license-files`), so copy it
# alongside README before installing the project.
COPY LICENSE README.md ./
COPY searxngr/ searxngr/
COPY tests/ ./tests/
# pytest ships in the image for the integration profile (tests/integration);
# it comes from the dev dependency group installed by `uv sync` above.
RUN uv sync

CMD ["searxngr"]
