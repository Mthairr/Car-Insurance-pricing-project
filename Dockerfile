# Car insurance pricing API image.
# Build : docker build -t prime-api .
# Run   : docker run -p 8000:8000 prime-api
FROM python:3.14-slim

COPY --from=ghcr.io/astral-sh/uv:0.11.32 /uv /usr/local/bin/uv

WORKDIR /app

# Install into /app/.venv from uv.lock only: same exact versions as in CI and locally.
# Bytecode is compiled at build time so the API starts faster.
ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    PATH="/app/.venv/bin:$PATH"

# Dependencies first: as long as pyproject.toml and uv.lock do not change, Docker
# reuses this cached layer and reinstalls nothing on the following builds.
# --no-dev: no test or lint tools in the production image.
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-install-project --no-cache

# Code and artifacts needed at runtime (no notebooks, no training data, no tests:
# see .dockerignore).
COPY api/ ./api/
COPY models/ ./models/

# Run as a non-root user: a compromised API process gets no root rights in the container.
RUN useradd --create-home appuser
USER appuser

EXPOSE 8000

# Render (and any Docker orchestrator) provides the port through the PORT variable;
# locally, without this variable, it falls back to 8000.
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD python -c "import os,urllib.request; urllib.request.urlopen('http://localhost:' + os.environ.get('PORT', '8000') + '/health')"

CMD ["sh", "-c", "uvicorn api.main:app --host 0.0.0.0 --port ${PORT:-8000}"]