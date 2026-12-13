# Local setup
Clone with `git clone https://github.com/daniel-madden/pitts-ple.git`, enter pitts-ple and run ./scripts/setup.sh then ./scripts/start.sh. Use one process on loopback. Settings live under .lab. Run ./scripts/test.sh for offline tests.

Run ./scripts/upstream.sh to prepare and validate the separate pinned Google checkout (default ../ple, override with absolute PLE_ROOT). Do not modify the sample. Install Docker Engine and start it, then run `uv tool install harbor==0.20.0 --with websockets`. Use a dedicated Linux evaluator host with sufficient disk and CPU per upstream eval/README.md.
In Tasks and Runs, start the mocked cistern task. Set repairs to zero to retain the initial failure. Cancel a repeat before it finishes. Expand a result to inspect evidence.

## Optional evaluator
On this Codex machine prepend /workspace/bin to PATH for the installed Harbor. Else use the installation above. In Setup enter a gated Hugging Face read token or export HF_TOKEN before launch, then Verify access. The check calls the dataset auth-check endpoint. Restart to clear in-memory credentials.

Follow upstream docs/local-models.md to configure trusted self-hosted gates reachable by Docker, with no upstream metered fallback. Set MODEL_API_KEY and JUDGE_API_KEY in the launching shell, verify both are free and authorized for the data, then export PITTS_FREE_LOCAL=yes. For nondefault ports export PITTS_AGENT_PORT and PITTS_JUDGE_PORT to match the UI (default 8090). Choose self-hosted, save model IDs and loopback ports, and probe both. The test requires a structured function call. Check host resources (up to 6 CPUs and 16.25 GB per slot plus images). Start with kit check, then preflight a single task in Tasks and Runs. ENTRY and OUTPUT denote isolated folders under PLE_ROOT/runs. The harness source is copied unchanged for E0. Only development model settings change. Exports go to that temporary entry. Keep the entire external workspace private.

For independently authorized CLI setups only, consult docs/models.md and eval/README.md in PLE_ROOT for MODEL_PROXY_URL/KEY or personal provider model_api and JUDGE_* settings. From PLE_ROOT use uv run python -m kit check <entry> --env-file <private-file> --cancel-test and uv run python eval/run.py <entry> --env-file <private-file> --tasks <id> --trials 1 --no-export. These operations can incur charges and are not authorized here.

## Submission review
Run configuration and artifacts checks in Submission. Review the results for the clean commit. They are separate from runtime validation. After genuine development runs, follow upstream docs/artifacts.md to collect official exports without editing manifests. Preserve actual agent and judge provenance. Download a proposed sponsored submission.yaml from Submission, review and apply the model change only as permitted, then repeat the official checks. Inspect secrets manually. Prepare the Kaggle writeup and figures separately. Only the researcher publishes or submits.

## VVQL
Run ./scripts/test.sh after setup. For browser tests install Chromium or run .venv/bin/playwright install chromium. Test Lab is the seventh tab. It remains usable without an upstream checkout. The optional Docker resource probe is CLI-only. See TESTING.md. For the in-memory artifact contract after upstream setup, use ../ple/.venv/bin/python scripts/artifact_contract.py with PLE_ROOT pointing to that checkout.

The default view is now Engineering. Select Research to access Test Lab. To start engineering only run `PITTS_DISABLE_PLE=1 ./scripts/start.sh`. Local host access and setup for an already isolated inference server are described in [WORKSTATION.md](WORKSTATION.md). The offline draft URL after setup is http://127.0.0.1:8765/studio/assets/index.html .
