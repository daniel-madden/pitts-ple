#!/bin/bash
# Optional internal synthetic container check. Network only for image and wheels.
set -eu
cd "$(dirname "$0")/.."
context=$(mktemp -d)
image=pitts-qualification-$$
trap 'docker image rm "$image" >/dev/null 2>&1 || true; python3 -c "import shutil,sys;shutil.rmtree(sys.argv[1])" "$context"' EXIT
cp --parents requirements.txt serve.py taskbridge.py pitts/engine.py tests/__init__.py tests/support/{__init__,protocol,simulator,resource_probe}.py "$context"
python3 -m pip download --no-cache-dir --only-binary=:all: -q -r requirements.txt -d "$context/wheels"
cat >"$context/Dockerfile" <<'BUILD'
FROM python:3.12-slim@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016
WORKDIR /probe
COPY . .
RUN chmod -R a+rX /probe && pip install --no-index --no-cache-dir --find-links=wheels -r requirements.txt
ENV HOME=/home/test PYTHONDONTWRITEBYTECODE=1
USER 10001
CMD ["python","-m","tests.support.resource_probe"]
BUILD
docker build --network none -t "$image" "$context"
docker image inspect "$image" --format 'Probe image bytes {{.Size}}'
docker run --rm --network none --cap-drop ALL --security-opt no-new-privileges --cpus=2 --memory=4g --pids-limit=512 --read-only --tmpfs /tmp:size=1g --tmpfs /home/test:size=1g,uid=10001 "$image"
