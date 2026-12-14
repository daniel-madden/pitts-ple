#!/bin/bash
set -eu
cd "$(dirname "$0")/.."
export UV_CACHE_DIR="${UV_CACHE_DIR:-$PWD/.lab/cache}"
url="http://127.0.0.1:8765"

if [ "${PITTS_OFFLINE:-0}" != "1" ] && git rev-parse --abbrev-ref --symbolic-full-name '@{u}' >/dev/null 2>&1; then
  if [ -z "$(git status --porcelain)" ]; then
    git pull --ff-only --quiet 2>/dev/null || echo "Offline or upstream unreachable; continuing with local checkout."
  fi
fi

if [ "${PITTS_OFFLINE:-0}" = "1" ]; then
  uv sync --frozen --offline --quiet
  run_args=(--offline --frozen)
else
  if uv sync --frozen --quiet 2>/dev/null; then
    run_args=(--frozen)
  else
    echo "Dependency sync offline fallback."
    uv sync --frozen --offline --quiet
    run_args=(--offline --frozen)
  fi
fi

if [ "${PITTS_NO_BROWSER:-0}" != "1" ] && [ -n "${DISPLAY:-}${WAYLAND_DISPLAY:-}" ] && command -v xdg-open >/dev/null 2>&1; then
  (sleep 1; xdg-open "$url" >/dev/null 2>&1 || true) &
fi

exec uv run "${run_args[@]}" uvicorn lab.app:app --host 127.0.0.1 --port 8765
