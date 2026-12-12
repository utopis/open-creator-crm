# Stage 1: Build React + Vite + TypeScript frontend
FROM node:22-slim AS web-builder
WORKDIR /web
COPY web/package.json web/package-lock.json* ./
RUN npm install --no-audit --no-fund
COPY web/ ./
RUN npm run build

# Stage 2: Python 3.13 runtime with uv
FROM python:3.13-slim AS runtime

WORKDIR /app

# Install uv from official image binary for fast reproducible installs
COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv

COPY pyproject.toml README.md LICENSE .env.example ./
COPY app ./app
COPY --from=web-builder /web/dist ./web/dist

RUN uv sync --no-dev --no-install-project && uv pip install --no-deps .

RUN mkdir -p /app/data

ENV PORT=8106
ENV HOST=0.0.0.0
ENV FORWARDED_ALLOW_IPS="127.0.0.1,::1,10.0.0.0/8,172.16.0.0/12,192.168.0.0/16,fc00::/7"

EXPOSE 8106

# Respect $PORT for Railway / Render / Fly.io deploys; exec keeps uvicorn as PID 1.
CMD ["sh", "-c", "exec uv run uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8106}"]
