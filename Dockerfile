# syntax=docker/dockerfile:1

# Build: the -dev variant of the Docker Hardened Image has a shell and is root,
# so we can install dependencies. Runtime: the minimal variant (no shell, no
# package manager, nonroot user). Both share the same Python install path,
# so the virtualenv built here runs unchanged in the runtime stage.
# Images are pinned by digest and written inline (not via ARG) so Dependabot can update them.

# ---------- build ----------
FROM dhi.io/python:3.15-dev@sha256:f1e7def2527bba3205749c11b13b401c5ec2e0bd3ef91f71be380c0e64a95ae0 AS build

COPY --from=ghcr.io/astral-sh/uv:0.13.13@sha256:b22461f453ec935bce4a4c3f81f6a0b108868936a28d19ba268187a561bb27af /uv /usr/local/bin/uv

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never \
    UV_PROJECT_ENVIRONMENT=/app/.venv

WORKDIR /app

# Dependencies first, so this layer is cached until uv.lock changes
RUN --mount=type=cache,target=/root/.cache/uv \
    --mount=type=bind,source=uv.lock,target=uv.lock \
    --mount=type=bind,source=pyproject.toml,target=pyproject.toml \
    --mount=type=bind,source=.python-version,target=.python-version \
    uv sync --locked --no-dev --no-install-project

# Then the project itself, installed as a regular (non-editable) package
COPY pyproject.toml uv.lock .python-version README.md ./
COPY src ./src
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --locked --no-dev --no-editable

# ---------- runtime ----------
FROM dhi.io/python:3.15@sha256:e8b42dfa624fca10140536ae2244c711c772f8fd03ee2f860bfb482299a05f1d AS runtime

WORKDIR /app
# Only the virtualenv: no uv, no sources, no build tools
COPY --from=build /app/.venv /app/.venv
ENV PATH="/app/.venv/bin:$PATH" \
    PYTHONUNBUFFERED=1

# The DHI runtime image already runs as the nonroot user; stated for clarity
USER nonroot
EXPOSE 8000

# No shell or curl in this image, so the check uses Python
HEALTHCHECK --interval=30s --timeout=3s --start-period=5s --retries=3 \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/books', timeout=2)"]

# ADMIN_USERNAME and ADMIN_PASSWORD must be provided at runtime (docker run -e / --env-file).
# uvicorn is called directly because main() binds to 127.0.0.1, which is unreachable from outside the container.
ENTRYPOINT ["uvicorn", "--factory", "python_simple_api:create_app", "--host", "0.0.0.0", "--port", "8000"]
