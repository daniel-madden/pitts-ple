#!/bin/bash
set -eu
cd "$(dirname "$0")/.."
export UV_CACHE_DIR="${UV_CACHE_DIR:-$PWD/.lab/cache}"
uv run --frozen ruff check lab tests pitts
if [ "${1:-}" = official ]; then
 cd "${PLE_ROOT:-../ple}"
 exec uv run --offline python -m kit validate "$OLDPWD"
fi
exec uv run --offline --frozen python -m lab.verification "$@"
