#!/bin/bash
set -eu
cd "$(dirname "$0")/.."
export UV_CACHE_DIR="${UV_CACHE_DIR:-$PWD/.lab/cache}"
exec uv run --frozen uvicorn lab.launch:create --factory --host 127.0.0.1 --port 8765
