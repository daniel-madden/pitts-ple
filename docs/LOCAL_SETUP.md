# Local setup (CachyOS / Linux)

## 1. Install once
On CachyOS (Arch-based Linux), ensure base prerequisites are installed:
```bash
sudo pacman -S --needed git python uv docker
sudo systemctl enable --now docker
sudo usermod -aG docker "$USER"   # log out/in once for group membership
```

Clone and initialize PITTS:
```bash
git clone https://github.com/daniel-madden/pitts-ple.git
cd pitts-ple
./scripts/setup.sh
```

## 2. Launch PITTS
```bash
./scripts/start.sh
```
On launch, `scripts/start.sh`:
1. Checks for fast-forward updates if on a clean tracked branch (falls back gracefully when offline).
2. Synchronizes frozen dependencies via `uv sync --frozen` (falls back to `--offline` if disconnected).
3. Starts the local loopback server on `http://127.0.0.1:8765` and opens the competition interface automatically via `xdg-open` when a desktop session is active.

Set `PITTS_OFFLINE=1` to skip network checks, or `PITTS_NO_BROWSER=1` to skip opening a browser tab.

## 3. Official Evaluator Setup (Google PLE + Harbor)
Prepare the pinned Google PLE checkout (default `../ple`, override with absolute `PLE_ROOT`):
```bash
./scripts/upstream.sh
uv tool install harbor==0.20.0 --with websockets
```
Ensure `harbor` is on `PATH` (typically `~/.local/bin` on CachyOS).

### Hugging Face dataset access
In **Setup**, paste your Hugging Face read token (held in memory only) or export `HF_TOKEN` before launch, then click **Verify access**.

### Self-hosted local models ($0.000 spend)
Follow `../ple/docs/local-models.md` to run a trusted local OpenAI-compatible server reachable from Docker (bind `0.0.0.0`, not only `127.0.0.1`, so verifier containers can reach it via the Docker bridge IP).
```bash
export MODEL_API_KEY=<local-key>
export JUDGE_API_KEY=<local-key>
export PITTS_FREE_LOCAL=yes
export PITTS_AGENT_PORT=8090
export PITTS_JUDGE_PORT=8090
```
In **Setup**, choose `self-hosted`, save model IDs and ports, and click **Probe local tools**. Then in **Evaluation**, preflight `check` and a single task (`Stage A` with `minimal`, `Stage B` with `PITTS`).

### Independently authorized CLI runs
Consult `../ple/docs/models.md` and `../ple/eval/README.md` for `MODEL_PROXY_URL`/`MODEL_PROXY_KEY` (Vertex AI proxy via `kit/model_proxy/start.sh`) or personal provider keys in a private `--env-file` outside the repository:
```bash
cd ../ple
uv run python -m kit check ../pitts-ple --env-file local.env --cancel-test
uv run python eval/run.py ../pitts-ple --env-file local.env --tasks <task-id> --trials 1 --no-export
```
Paid inference is disabled in the Lab UI ($0.000 authorized).

## 4. Verification and Submission
- Offline VVQL suite: `./scripts/test.sh`
- Browser walkthrough: `.venv/bin/playwright install chromium && ./scripts/test.sh browser`
- Standalone entry validation: `./scripts/entry.sh`
- In-memory artifact contract: `../ple/.venv/bin/python scripts/artifact_contract.py`
- Genuine `artifacts/` must be produced by `eval/run.py` and verified with `kit artifacts` before submission.
