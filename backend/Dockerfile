FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy
COPY --from=ghcr.io/astral-sh/uv:0.12 /uv /usr/local/bin/uv
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project
COPY . .
RUN useradd --create-home --uid 10001 aeai && mkdir -p var/media var/outbox && chown -R aeai /app/var
USER aeai
ENV PATH="/app/.venv/bin:$PATH" PORT=8000
EXPOSE 8000
# On start: apply migrations + load seed content (idempotent; safe with a single instance), then serve.
# Hosts that support a separate release step can run `python -m app.cli predeploy` there instead.
# --proxy-headers lets uvicorn report https correctly behind the host's TLS proxy.
CMD ["sh", "-c", "python -m app.cli predeploy && exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT} --proxy-headers --forwarded-allow-ips='*'"]
