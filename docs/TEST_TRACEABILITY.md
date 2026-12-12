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
