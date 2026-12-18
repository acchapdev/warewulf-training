# ---------- stage 1: validate content + build the static site with Zensical
FROM python:3.13-slim AS site
COPY --from=ghcr.io/astral-sh/uv:0.11 /uv /usr/local/bin/uv
WORKDIR /src
ENV UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --only-group docs --no-install-project
COPY zensical.toml ./
COPY docs ./docs
COPY scripts ./scripts
RUN uv run --no-sync zensical build \
 && uv run --no-sync python scripts/build_manifest.py docs site/manifest.json

# ---------- stage 2: runtime (FastAPI + uvicorn serving site + API)
FROM python:3.13-slim AS runtime
COPY --from=ghcr.io/astral-sh/uv:0.11 /uv /usr/local/bin/uv
ENV UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never \
    PATH="/app/.venv/bin:$PATH" \
    PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 \
    WW_SITE_DIR=/app/site WW_DATA_DIR=/data
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project \
 && rm /usr/local/bin/uv
COPY app ./app
COPY --from=site /src/site ./site
RUN useradd --system --uid 10001 --home-dir /app ww \
 && mkdir -p /data && chown ww:ww /data
USER ww
VOLUME ["/data"]
EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=3s --start-period=10s --retries=3 \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8080/healthz', timeout=2).status == 200 else 1)"
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8080", "--proxy-headers", "--forwarded-allow-ips", "*"]

LABEL org.opencontainers.image.title="ww-tutorial" \
      org.opencontainers.image.description="Warewulf 4.6 incoming-admin tutorial with progress tracking"
