#!/bin/bash
set -eu
cd "$(dirname "$0")/.."
dir=${PLE_ROOT:-"$PWD/../ple"}
sha=5cf736f8b6e6f28eea71cae52de0c3bedaa88fa2
if [ ! -e "$dir" ]; then
 git clone --no-checkout https://github.com/google-research/ple.git "$dir"
 git -C "$dir" checkout --detach "$sha"
fi
test "$(git -C "$dir" rev-parse HEAD)" = "$sha" || { echo 'Choose a fresh external PLE_ROOT'; exit 1; }
export UV_CACHE_DIR="${UV_CACHE_DIR:-$PWD/.lab/cache}"
root=$PWD
cd "$dir"
uv run python -m kit validate sample_submissions/minimal
uv run python -m kit validate "$root"
