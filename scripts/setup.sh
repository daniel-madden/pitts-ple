#!/bin/bash
set -eu
cd "$(dirname "$0")/.."
export UV_CACHE_DIR="${UV_CACHE_DIR:-$PWD/.lab/cache}"
python3 -V
git --version
uv --version
uv sync --frozen
.venv/bin/python -m lab.storage
for tool in docker harbor; do command -v "$tool" || echo "Optional evaluator dependency missing: $tool"; done
