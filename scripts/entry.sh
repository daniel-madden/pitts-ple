#!/bin/bash
# Stage only the committed source entry. No official artifacts are generated here.
set -eu
cd "$(dirname "$0")/.."
export UV_CACHE_DIR="${UV_CACHE_DIR:-$PWD/.lab/cache}"
out=$(mktemp -d)
git archive HEAD serve.py taskbridge.py pitts/engine.py requirements.txt submission.yaml LICENSE | tar -xf - -C "$out"
revision=$(git rev-parse HEAD)
echo "Source revision $revision"
git -C "$out" init -q -b main
git -C "$out" add -- .
stamp=$(git show -s --format=%cI HEAD)
GIT_AUTHOR_DATE="$stamp" GIT_COMMITTER_DATE="$stamp" git -C "$out" -c user.name="PITTS packaging" -c user.email="package@localhost.invalid" -c commit.gpgSign=false commit -qm "Stage standalone source from $revision"
git -C "$out" rev-parse HEAD
printf 'Standalone source only, no artifacts. Directory %s\n' "$out"
cd "${PLE_ROOT:-../ple}"
uv run --offline python -m kit validate "$out"
