# Linux runner for juw.12 per-parent builds. Old Lean toolchains link executables (mathlib's `cache`)
# that macOS 27's dyld rejects (__DATA_CONST missing SG_READ_ONLY); Linux has no such check.
#   docker build -t mathgraph-elab -f lean/elab.Dockerfile lean
#   docker run --rm -v "$PWD":/repo -v mathgraph-elan:/root/.elan -v mathgraph-elab-work:/work -e JUW12_WORK=/work mathgraph-elab \
#     uv run python -m mathgraph.discovery.temporal_elab build-parents --retry-failed
FROM debian:bookworm-slim
RUN apt-get update && apt-get install -y --no-install-recommends git curl ca-certificates zstd xz-utils \
    && rm -rf /var/lib/apt/lists/*
RUN curl -sSf https://raw.githubusercontent.com/leanprover/elan/master/elan-init.sh | sh -s -- -y --default-toolchain none
RUN curl -LsSf https://astral.sh/uv/install.sh | sh
ENV PATH=/root/.elan/bin:/root/.local/bin:$PATH UV_PROJECT_ENVIRONMENT=/venv
RUN git config --global --add safe.directory '*'
WORKDIR /repo
