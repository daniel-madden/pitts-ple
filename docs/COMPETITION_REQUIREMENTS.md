# Authority and limits

Verified on 2026-12-14 against all four authoritative sources:
- `https://github.com/google-research/ple` at HEAD `5cf736f8b6e6f28eea71cae52de0c3bedaa88fa2` (latest commit: *Add Gemini 4 Carbon, Neon, and Hydrogen to the Google-sponsored models*), including `kit/`, `eval/`, `docs/{models,local-models,protocol,artifacts,rules}.md`, and `sample_submissions/`.
- `https://ple-bench.com/competition/guide`
- `https://ple-bench.com/competition/agents`
- `https://www.kaggle.com/competitions/physical-engineerings-last-exam`

The unchanged external `sample_submissions/minimal` is baseline E0. Other official starter harnesses (`plan-verify`, `custom-openai`, `local-model`, `node-protocol`, `hermes-opus`, `pi-opus`, `agy-gemini`) are also available in `../ple/sample_submissions/` for reference. PITTS copies Google's Apache-2.0 `taskbridge.py` and dependencies and modifies `serve.py`, `pitts/engine.py`, and `submission.yaml`.

## Official Competition & Submission Rules
- **Working submission deadline**: January 5, 2027, at 23:59 UTC.
- **Benchmark scope**: 29 public development tasks (gated Hugging Face dataset `google/physical-engineerings-last-exam`) and 56 hidden test tasks across Structural (10), Civil (18), Electrical (27), and Mechanical (30) engineering.
- **Sponsored models (11 total in `5cf736f`)**: `google-cloud/gemini-4-argon`, `google-cloud/gemini-4-carbon`, `google-cloud/gemini-4-neon`, `google-cloud/gemini-4-hydrogen`, `google-cloud/gemini-3.8-flash`, `google-cloud/gemini-3.1-pro-preview`, `google-cloud/claude-opus-5-5`, `google-cloud/gpt-oss-120b`, `google-cloud/glm-5.2`, `google-cloud/gemma-4-26b`, `google-cloud/llama-4-maverick`. Entries must declare one of these `google-cloud/<id>` models in `submission.yaml` (no personal keys or self-hosted servers in final submissions).
- **Entry layout**: Single Git commit containing `submission.yaml`, `serve.py`, any supporting harness code (`pitts/engine.py`, `taskbridge.py`, `requirements.txt`), an Apache-2.0 or MIT `LICENSE`, and `artifacts/` produced by `eval/run.py` on the 29 dev tasks.
- **Kaggle Writeup**: One Writeup (≤ 2,000 words) covering all 5 Stage 1 rubric criteria, a Media Gallery cover image, 3 required figures (architecture diagram, score-vs-cost plot, failure breakdown on the 29 dev tasks), the GitHub repository URL under Project Links, and the 40-character commit SHA (`git rev-parse HEAD`) at the top.
- **Repository & artifact limits**: Keep repository including full history under 1 GiB. Keep `artifacts/` under 512 MiB and 10,000 files, no symlinks or Git LFS. Do not create or edit `artifacts/` or `manifest.json` by hand.

## Qualification Contract at Pinned HEAD (`5cf736f`)
`kit check` runs: `submission.yaml`, `files`, `build`, `model`, `listen`, `smoke`, `mcp`, optional `cancel` (`--cancel-test`), and `artifacts`. Inspect `ready`, `untested`, and `unready` in `check.json` even on exit 0. `--no-smoke` cannot qualify. CLI from `../ple`:
- `uv run python -m kit validate <entry>`
- `uv run python -m kit build <entry> --rebuild`
- `uv run python -m kit check <entry> --cancel-test --rebuild --work <private-directory>`
- `uv run python eval/run.py <entry> --env-file <private-file> --tasks <id>`

Container and protocol limits:
- **Build (`install`)**: Clean `debian:bookworm` as root with internet, 30 min timeout; only `/opt/harness` is archived (≤ 2 GiB compressed, ≤ 8 GiB unpacked, ≤ 8 GiB per file, ≤ 1,024 chars filename/link target).
- **Serve (`serve`)**: Read-only `/opt/harness`, uid 1000, 2 CPUs, 4 GB RAM, 512 processes, 1 GB writable `/tmp` and `$HOME`, listen on `0.0.0.0:$PORT` within 120 s, outbound traffic restricted to declared model endpoint via `HTTPS_PROXY`, 6 hours per dev task.
- **Protocol v1**: UTF-8 JSON WebSocket frames ≤ 16 MiB, up to 8 concurrent requests, ≤ 128-char IDs, 20 malformed frames max, 10 s cancel grace, 120 s default / 600 s max `exec`, 100,000 output bytes, 10,000,000 bytes per read/write/HTTP payload, whole-number usage counts through $2^{53}-1$.
- **Artifacts**: Refused if absent, archive instead of directory, LFS-tracked, > 512 MiB, or > 10,000 files. Per-task score 0 for symlinks/submodules, LFS pointers, case collisions, unsafe paths, nesting > 64, path > 1,024 B, name > 255 B, file > 95 MiB, > 2,000 deliverables, or > 256 MiB per task.

## Standalone Source Staging
`./scripts/entry.sh` stages committed standalone harness files (`serve.py`, `taskbridge.py`, `pitts/engine.py`, `requirements.txt`, `submission.yaml`, `LICENSE`) into a temporary Git repository and validates it with `kit validate`. It never writes `artifacts/` and is not itself a submission package; genuine official exports must come from `eval/run.py` on the evaluated commit.
