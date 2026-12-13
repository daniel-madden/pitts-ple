# Verification baseline and traceability
PR 1 merged from 81fd9d296e8eb15644d3362217e6ecf05a5d3df1 into 79f89a3e48f30c89e34b8173fd4881b956037cfd with identical tree. Clean work checkout, switched to codex/pitts-verification-lab from fetched main. Original scripts/test.sh passed Ruff and 13/13 tests. Baseline coverage.py rerun, 510/828 statements and 72/264 branches excluding unchanged taskbridge. Original CI ran setup, tests and upstream configuration only. No Docker images cached.

Evidence below names test files under tests. Baseline status describes the original tests only. See QUALIFICATION.md for subsequent runs. V refers to Directive 2.1 and G to pinned Google sources in TEST_RESEARCH_SOURCES.

ID | Requirement and source | Implementation | Baseline evidence and method | Risk / gap
---|---|---|---|---
APP | V46–49 six views and next action | lab/app, static | test_lab HTTP partial | medium, browser journeys
AUTH | V50–53 token, gates, profiles, ports, keys, budget, origin | app, evaluation | test_lab, test_eval denial | critical, redirects, successful probe
JOB | V41 demo, limit, cancel, history | jobs, storage | test_engine integration partial | high, crash and resource cleanup
DEV | G eval selection, cohort, timeout, trials, cancellation, export, regrade | evaluation | test_eval preview | high, live execution blocked
SCI | V56–59 matching, charts, notes and downloads | research | test_research parser and ties | high, incomplete cohorts
SUB | G kit files, credentials, git, model and exports | submission | test_eval symlink | high, authentic provenance absent
CORE | V34–38 classify, verify, preserve, repair | engine, serve | test_engine, test_protocol | high, reviewed claims and single JSON
WS | G protocol task/exec/read/write/http/results/log/usage/done/error/cancel | taskbridge, serve | test_protocol mocked completion and cancellation | high, external endpoint and framing
KIT | G check stages and startup | submission.yaml, evaluation | official validate passed previously | critical, smoke/MCP/build/limits unverified
ART | G artifacts refusal, zero, warning | submission, evaluation | genuine refusal for missing exports | high, no measured tasks

## Current control and API map
The endpoint inventory test compares FastAPI's generated route map with 21 explicit paths, including /. Static assets are exercised in Chromium. Rows below refine the baseline IDs. Evidence is the named pytest node in the qualification JUnit and JSON reports. Pass means the stated observation only. Partial coverage and residual risk remain explicit.

ID | Controls and operations | Tests and status | Residual risk
---|---|---|---
APP | /, static assets, seven navigation buttons, Overview next action, /api/status | test_browser::test_journey and test_lab::test_local, navigation and status exercised | M, next action state not exhaustively tested
AUTH | /api/settings, /api/access, /api/probe, read token, Verify access, profile, agent/judge names and ports, Save settings, Probe | test_journey, test_local_policy, test_local_probe, test_zero, test_no_authorization, test_access and test_probe_rejects_wrong_value | H, positive token untested, ports and compatible probes exercised at API level
JOB | /api/demo, /api/runs, /api/cancel/{key}, repair limit, demo, refresh, job cancellation, history details | test_journey, test_jobs, test_restart and test_cancel_process | H, live evaluator shutdown unverified
DEV | /api/plan, /api/execute, operation, harness, parallel tasks, timeout, cohort, regrade reference, export, rebuild, no-smoke, cancellation switches, preflight and execute | test_plans, test_stage_contract, test_synthetic_result_pipeline, test_local_policy and test_journey, partial | H, gated controls not executed against live services
SCI | /api/research, /api/notes, /api/report, /api/csv, /api/figure/{key}/{metric}, matched cohort, metric, SVG download, rubric, type, body, record, CSV and Markdown | test_analysis, test_api, test_parser and test_journey | H, synthetic local data only, SVG and CSV via API
SUB | /api/submission, /api/target/{model}, Validate, Review artifacts, approved target, YAML download | test_catalog_and_target, test_artifact_limit, test_artifact_safety, test_api, scripts/artifact_contract.py and direct kit commands | H, no real exports, final model change unqualified
VV | /api/vv/inventory, /api/vv/start, /api/vv/history, /api/vv/report/{key}/{fmt}, suite, individual test, start, stop, refresh, diagnostics, repeat/replay, JSON and Markdown | test_inventory, test_journey, test_route_inventory and CLI profiles | H, partial GUI coverage for individual selection and repeat
PEQB | Discipline, family, behavior, fault, seed, difficulty, variants, operations, timeout and repairs | test_balances, test_peqb, test_transform, test_scripted_ablation and test_journey | H, not all GUI combinations tested
KIT | Test Lab official validate and prerequisite shortcut | shared plan and execution handlers, test_plans plus direct kit validation | H, shortcut click untested
CORE | Ledger, bounded ranking, candidate bytes, checkpoint, linked restore, clipping and retry | test_property, test_stateful, test_engine, test_protocol, test_simulation | H, non-atomic pair and semantic validity
WS | task, result, exec, read_file, write_file, http, MCP, usage, log, done, error and cancel | test_endpoint, test_isolation, test_contract, test_faults, test_document_containment | H, see PLE_SIMULATOR.md for deviations
KIT | Google submission, model, files, build, listen, smoke, MCP, cancel, artifact stages | kit validate/check/build/artifacts and internal Docker probe. See QUALIFICATION.md | critical, blocked before official runtime
ART | G artifact file, task, total, link, path, encoding and collision controls | in-memory official review, sparse boundary, missing folder refusal | H, manifests, Git history and exporter provenance not qualified

## Workstation slice
| ID | Requirement and implementation | Evidence | Residual risk |
|---|---|---|---|
| CAD-1 | SI scene and EKPK in pitts/workstation.py | test_scene, test_pipe, test_formulas, test_examples | High. Simplified beam domain, no regulatory verification |
| CAD-2 | Separate storage, strict HTTP guards and engineering-only launch | test_distribution with copied source, blocked socket connections and DNS, conflict check | Medium. No user authentication or pairing |
| CAD-3 | Manual edits, units, layers, material, stale results, preview, revision reopen, drawings, CSV, PNG, STL, Markdown and JSON | test_workbench with Chromium and export parsing | High. Selected controls, no proof of arbitrary CAD interoperability |
| CAD-4 | Workspace links, sample load, Test Lab and competition preservation | test_journey, minimal source kit validate | High. No successful official runtime |
| CAD-5 | Model discovery, selection and constrained proposal | test_local_adapter with two HTTP doubles and locked-layer rejection | High. No real model experiments |
| CAD-6 | Browser draft and transfer | test_workbench with 390 px, touch tap, network offline and reload | Medium. Physical devices and OS installation unverified |
