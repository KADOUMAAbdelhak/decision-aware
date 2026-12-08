# CPU-only image (linux/amd64, linux/arm64). Optional: the reported results were produced on
# macOS / Apple silicon (docs/reports/ENVIRONMENT.md). No data inside; mount the data root.
#   docker build -t decision-aware .
#   docker run --rm -v /path/to/data:/data -e DA_DATA_ROOT=/data decision-aware reproduce --dry-run
FROM python:3.11-slim

# LightGBM needs the OpenMP runtime
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 git \
    && rm -rf /var/lib/apt/lists/*
COPY --from=ghcr.io/astral-sh/uv:0.13 /uv /usr/local/bin/uv

WORKDIR /app
ENV UV_LINK_MODE=copy UV_COMPILE_BYTECODE=1 DA_OFFLINE=1
# Locked core + stats + ml. Add "--extra dl" for the neural models (CPU torch; large image).
ARG EXTRAS="--extra stats --extra ml"
COPY pyproject.toml uv.lock README.md ./
RUN uv sync --locked --no-install-project $EXTRAS
COPY . .
RUN uv sync --locked $EXTRAS

ENTRYPOINT ["uv", "run", "--no-sync", "da"]
CMD ["--help"]
