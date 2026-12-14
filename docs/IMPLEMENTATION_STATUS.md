# Implementation status

## Competition recovery (2026-12-14)
- General-purpose CAD/engineering workstation from PR #3 (`898ae0d`) preserved on `archive/engineering-workstation` and removed from the active competition branch (`codex/competition-recovery`).
- Local competition UI streamlined to the five required destinations: **Setup**, **Evaluation**, **Results**, **Test Lab**, and **Submission**.
- CachyOS/Linux launch workflow updated in `scripts/start.sh` (fast-forward update check with offline fallback, frozen dependency sync, automatic browser open).
- Standalone competition harness (`serve.py`, `taskbridge.py`, `pitts/engine.py`, `requirements.txt`, `submission.yaml`) remains independent of `lab/` and storage.

## Implemented and verified
- **Official configuration & standalone staging**: `scripts/upstream.sh` and `scripts/entry.sh` both pass `kit validate` against pinned `google-research/ple` (`5cf736f8b6e6f28eea71cae52de0c3bedaa88fa2`).
- **Official Docker container build**: `uv run --offline python -m kit build ../pitts-ple` succeeded on Docker 29.10.0 (`bundle 115 MiB, built in 62 s; serve image plebench-serve:b36a4c7a32c8ecf2`).
- **Official protocol & artifact contract**: `tests/support/protocol.py` is byte-identical to `../ple/kit/protocol.py`. `scripts/artifact_contract.py` passed. `kit artifacts ../pitts-ple` correctly refused absent `artifacts/` (0/29 dev tasks usable).
- **Harbor**: `harbor==0.20.0` with `websockets` installed and verified.
- **Official starter harness review**: Inspected `../ple/sample_submissions/` (`minimal`, `plan-verify`, `custom-openai`, `local-model`, `node-protocol`, `agy-gemini`, `hermes-opus`, `pi-opus`). `minimal` is baseline E0; `plan-verify` adds planner/worker/verifier roles with time-share budgets; `custom-openai` / `local-model` adds `edit_file`, dynamic MCP discovery (`mcp_find`/`mcp_call`), streaming, thinking-block preservation, and context compaction.
- **Internal VVQL & browser checks**: Offline VVQL suite (112/112 cases) and Chromium journey across all five destinations (`test_browser.py::test_journey`) passed with $0.000 spend.

## External blockers for Stage A / Stage B (first real experiment)
The executable official workflow is ready, but the first real development-task run cannot execute inside this remote VM because:
1. **`HF_TOKEN` is unset** — the researcher's Hugging Face read token for the gated dataset `google/physical-engineerings-last-exam` is not configured in this environment.
2. **No authorized inference or judge endpoint is configured** — `MODEL_PROXY_URL`, `MODEL_PROXY_KEY`, `MODEL_API_KEY`, `JUDGE_BASE_URL`, `JUDGE_API_KEY`, and `PITTS_FREE_LOCAL` are all unset, and authorized paid spend is **$0.000**.

## Next measured experiment (on researcher's CachyOS host)
1. **Prerequisites on CachyOS**:
   - Ensure Docker is running (`sudo systemctl enable --now docker`) and Harbor is installed (`uv tool install harbor==0.20.0 --with websockets`).
   - Run `./scripts/upstream.sh`.
   - Export `HF_TOKEN` (or verify in **Setup**) and configure either:
     - a trusted self-hosted OpenAI-compatible model/judge server bound to `0.0.0.0` (`PITTS_FREE_LOCAL=yes`, `MODEL_API_KEY`, `JUDGE_API_KEY`), or
     - an explicitly authorized `kit/model_proxy/start.sh` (`MODEL_PROXY_URL`, `MODEL_PROXY_KEY`) in a private `local.env` outside the repository.
2. **Stage A (Baseline E0)**: Run `kit check ../ple/sample_submissions/minimal --cancel-test` then `eval/run.py ../ple/sample_submissions/minimal --tasks engineers-estimate-check --trials 1 --no-export` (or another representative dev task).
3. **Stage B (Matched PITTS)**: Run `kit check ../pitts-ple --cancel-test` then `eval/run.py ../pitts-ple --tasks engineers-estimate-check --trials 1 --no-export` with identical model, judge, task, and budget.
4. Record actual task score, rubric results, deliverables, runtime, model/tool calls, token usage, errors, and failed constraints before modifying harness architecture.

## Historical VVQL notes
VVQL foundation (21 tests), simulator (WebSocket/HTTP/MCP/cancellation), PEQB v1 (17 scripted families), resilience (18 security/fault tests), and 14 targeted mutants remain intact. No official benchmark scores or `artifacts/` exist yet.

## Research evidence supplement · 2026-12-14

[PR 5](https://github.com/daniel-madden/pitts-ple/pull/5) adds sealed terminal records, registered comparisons, a paired scripted control, linked synthetic replay, separate human observations, scoped exports, rubric links and official artifact provenance summaries. See [workflow](RESEARCH_EVIDENCE.md) and [qualification](QUALIFICATION.md). The public competition entry is unchanged.

The new environment has Harbor 0.20.0 under /workspace/bin. Add this directory to PATH for this instance. Dataset verification, authorized unmetered gates and sponsored runtime settings are absent. Current rules pages need rechecking. The UI never asserts submission eligibility. Live development replay, billed-cost plots and automatically collected engineering reasoning from official tasks remain unavailable. Research archives deliberately omit private prose. No automatic Kaggle submission.
