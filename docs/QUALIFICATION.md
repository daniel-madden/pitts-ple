# VVQL qualification record · 2026-12-12
This is internal engineering evidence, not Google certification, a PLE score, licensed design approval or an assertion of real-model generalization. PR 1 baseline, authority and traceability are in TEST_TRACEABILITY.md. The implementation history records the tested changes. Reproduce with ./scripts/setup.sh, ./scripts/test.sh qualification, ./scripts/test.sh mutation and ./scripts/test.sh stress on Linux with Chromium.

## Evidence boundaries
Q0 means unverified. Test reports distinguish Q1 unit, Q2 integration, Q3 simulated protocol and Q4 adversarial evidence independently. A dimension requires all named modules in the selected full suite without failures or skips. An individual replay never establishes a dimension. Q5 requires actual runtime validation, Q6 real development measurements and Q7 a qualified submission including artifacts, rules, repository and writeup. Q5–Q7 are all unmet. This is not an additive rating.

## External checks
- Public PLE HEAD matched 5cf736f8b6e6f28eea71cae52de0c3bedaa88fa2. No independent confirmation from blocked competition websites.
- Official kit validate passed for the unchanged minimal and PITTS. The separate in-memory contract script used kit.artifacts.review on synthetic entries including missing directories, archive, links, submodules, LFS, case collisions, invalid and long paths and size/count boundaries.
- Real kit artifacts refused the absent export folder, 0/29 usable. No legitimate development artifacts are available. No synthetic entries were written there.
- Clean-environment kit check --cancel-test exited 1. Configuration passed, model settings failed for absent MODEL_PROXY_URL and MODEL_PROXY_KEY, cancellation did not run, ready was false. No authorized unmetered gates or HF access. The independent kit build --rebuild attempt failed twice at the upstream builder Dockerfile line 26, curl exit 22 while installing uv/Node. No evaluator modifications. No successful official smoke, MCP, cancellation or development run.
- The separate no-network Docker probe ran with a read-only root, two 1 GiB writable mounts and non-root user. Fresh image 170,508,893 bytes, startup 0.789 s, wall 2.955 s, child CPU 0.895 s, child peak 58,908 KiB, two processes sampled. Requested 2 CPUs, 4 GiB, 512 PIDs. Visible cgroup values were 4 CPUs, 32 GiB and unlimited PIDs. Those three ceilings remain unverified. The probe image size is not the official bundle size.

## Experimental scope
- 17 families × 20 deterministic seeds in full qualification give 340 oracle control sets. Each checks positive and deliberately corrupted outputs. The separate production-loop test runs each family once at seed 82 through a scripted gateway with linked JSON and CSV. The repair ablation uses two more matched sessions. Scenario profiles are test doubles. No real model is scored.
- All 14 selected mutants were killed, with a clean passing control per mutant. Nine source mutations cover stale evidence, review status, cancellation, restoration, score handling, Pareto logic, budget and size checks. Five oracle mutations cover units, feasibility, conversion, tolerance and consistency. No survivors, invalid mutants or timeout classifications. The 100% detection rate applies only to those hand-selected mutations.
- The 15-case stress preset passed. In 25 consecutive sessions the harness held seven file descriptors at each sample. RSS moved from 55,168 to 55,740 KiB. These observations cannot rule out a long-term leak. The optional 100-session soak is distinct.
- Credentials and quota authorization are independent. No inference provider connected, zero API charges. The fake auth and judge profiles are transport checks only.

## Local qualification run
At 60e814d2704b4cea3dee954b98fd0cd91a229119 the qualification profile collected and ran 113 cases. 113 passed, none failed, skipped, blocked or interrupted in that profile. External checks above are separate. See [case results, mutation controls and coverage](evidence/vvql.json). GitHub Actions [run 49031435523](https://github.com/daniel-madden/pitts-ple/actions/runs/49031435523) passed offline, browser and official checks. Manual extended job skipped. [Narrow Test Lab view](evidence/test-lab.png) captures two intentionally failed wrong-unit scenarios and cancellation during a browser journey. The screenshot follows a presentation polish pass, retested separately in Chromium.

| Scope | Statements | Branches |
|---|---|---|
| Project Python including adapted serve.py | 1,071 / 1,130 (94.78%) | 339 / 398 (85.18%) |
| Unmodified Google taskbridge.py | 263 / 555 (47.39%) | 63 / 178 (35.39%) |

Coverage counts Python application and harness source, including child harness data remapped only after byte comparison. Test support, browser JS and shell are outside this measurement. The 95% critical module target remains unmet in serve.py (90.19%), evaluation.py (90.24%), submission.py (90.91%) and verification.py (94.16%). Core engine reached 99.40%. Worker wall 83.009 s, CPU 16.805 s, peak 306,248 KiB. CPU and RSS describe the worker, not the full process tree.

## Remaining risks
The matrix includes partial controls. No exhaustive GUI, accessibility, fault-stage, protocol permutation or statistical significance qualification. Deadline handling, failed restoration, provider retries and service shutdown require further testing under real constraints. No semantic guarantee for arbitrary engineering deliverables. The adverse scenarios cover selected scripted actions, not all possible model behavior. No comparison between different real models. Additional steps before submission include an authorized model smoke test, a genuine one-task baseline, representative matched development runs, official exports and validation, and independent review of the current rules and writeup.

## Competition recovery update · 2026-12-14
- Archived PR #3 CAD workstation on `archive/engineering-workstation` and recovered competition-focused codebase on `codex/competition-recovery` with five UI destinations (Setup, Evaluation, Results, Test Lab, Submission).
- Authoritative web sources (`google-research/ple` at `5cf736f8b6e6f28eea71cae52de0c3bedaa88fa2`, `ple-bench.com/competition/guide`, `ple-bench.com/competition/agents`, and Kaggle competition page) verified live.
- Official Docker bundle build (`uv run --offline python -m kit build ../pitts-ple`) succeeded on Docker 29.10.0 (`bundle 115 MiB, built in 62 s; serve image plebench-serve:b36a4c7a32c8ecf2`).
- Harbor `0.20.0` with `websockets` installed; `./scripts/entry.sh` standalone validation and `scripts/artifact_contract.py` passed; `kit artifacts` refused absent `artifacts/` (0/29).
- Q5–Q7 remain unmet because `HF_TOKEN` and an authorized model/judge endpoint are not configured in this environment ($0.000 paid spend).


## Competition evidence supplement · 2026-12-14

Started at 7611fc27e94f002f11f79efc014a210ff1796534 with 112/112 passing offline. After the research changes, offline passed 119/119. Qualification including Chromium passed 120/120, zero skips. These are overlapping suites. Linux qualification worker measured 48.95 seconds wall, 8.79 seconds CPU and 295,628 KiB peak worker RSS excluding child processes. The browser walkthrough also passed separately after a label edit.

Project-owned Python statement coverage was 1,460/1,534 (95.18%) and branch coverage 505/572 (88.29%). Vendored taskbridge was separate at 263/555 statements and 63/178 branches. Statement coverage was 99.40% for pitts/engine.py, 99.16% for lab/evidence.py, 90.19% for serve.py and 87.55% for lab/evaluation.py. The latter two miss the individual 95% target. JavaScript and real container execution are outside those coverage figures. All 14 existing targeted mutants were detected. The mutation set does not cover every new check.

The app executed genuine pinned kit validation (exit 0) and artifact review (exit 1, missing folder, 0/29 usable). The standalone entry validated and the upstream artifact API boundary script passed. The clean-environment cancellation check stopped at model settings because MODEL_PROXY_URL and MODEL_PROXY_KEY were absent. No live task, runtime qualification, artifact generation or paid inference. The selected scripted cistern results are documented in [the research guide](RESEARCH_EVIDENCE.md).
