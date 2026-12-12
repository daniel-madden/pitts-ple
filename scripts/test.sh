#!/bin/bash
set -eu
cd "$(dirname "$0")/.."
export UV_CACHE_DIR="${UV_CACHE_DIR:-$PWD/.lab/cache}"
uv run --frozen ruff check lab tests pitts
uv run --frozen pytest -q
