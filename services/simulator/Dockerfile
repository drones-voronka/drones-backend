# Python 3.11 + uv
FROM python:3.11-slim

COPY --from=ghcr.io/astral-sh/uv:latest /uv /bin/uv

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy

RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg unar ca-certificates && rm -rf /var/lib/apt/lists/*
RUN mkdir -p /samples

WORKDIR /app

COPY pyproject.toml ./
RUN uv sync

COPY . .
RUN chmod +x entrypoint.sh

ENTRYPOINT ["./entrypoint.sh"]
