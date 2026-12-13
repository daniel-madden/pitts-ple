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

## Workstation rerun · 2026-12-13
Baseline 1ee74c1 passed 112 offline cases. The expanded suite passed 119 offline and 121/121 in [qualification](evidence/workstation.json), including both browser journeys. No skipped or failed cases inside the profile. Python statements 1,337/1,414 (94.55%), branches 391/456 (85.75%). taskbridge.py separately covered 263/555 statements and 63/178 branches. Worker elapsed 143.947 s, CPU 30.795 s, peak RSS 302,224 KiB. All 14 existing targeted mutations were killed. This does not measure new renderer mutation strength or JavaScript coverage. The per-module critical target remains incomplete.

The public upstream pin was unchanged. The minimal source staging directory passed kit validate. Initial packaging needed Git metadata before kit build could proceed. With a clean Git source, two builder attempts stopped fetching the Docker Hub token for Debian due to DNS failure. Clean kit check --cancel-test passed configuration and stopped at missing MODEL_PROXY_URL and MODEL_PROXY_KEY. No HF_TOKEN in the process environment, no genuine development artifacts, no authorized runtime or judge, and no API expenditure. Q5–Q7 remain unmet.

One local Chromium software-rendering sample at 1440 × 900 took 1,761 ms to reach the initial five-body status. A 15,578-byte synthetic file of 50 spaced beams imported in 636 ms. Tree selection took 305 ms, an inspector width change through recalculation took 287 ms, and JSON export took 76 ms (14,589 bytes). These Playwright wall times include automation overhead. They are single observations, not frame rates or cross-device benchmarks.
