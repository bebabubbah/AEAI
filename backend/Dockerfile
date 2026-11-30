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
# Migrations + seeding run separately (Railway preDeployCommand, or the compose `migrate` service).
# --proxy-headers lets uvicorn report https correctly behind Railway's TLS proxy.
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT} --proxy-headers --forwarded-allow-ips='*'"]
