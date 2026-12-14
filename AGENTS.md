# PITTS — Competition Development Rules

Read `README.md`, `docs/IMPLEMENTATION_STATUS.md`, `docs/COMPETITION_REQUIREMENTS.md`, `git status`, and relevant code first.

## Exclusive Objective
PITTS exists for one immediate purpose: win Google's Agent Harness on Physical-Engineering's Last Exam (PLE) competition on Kaggle (working submission deadline: January 5, 2027, 23:59 UTC).

Scope expansion is explicitly prohibited until the competition concludes. Do not build general-purpose CAD software, an engineering IDE, a mobile app, a commercial product, or additional UI workspaces beyond the five competition destinations (Setup, Evaluation, Results, Test Lab, Submission).

Every proposed change must answer **yes** to at least one of these six questions:
1. Does it improve official engineering task performance?
2. Does it reduce inference cost?
3. Does it improve execution reliability?
4. Does it help us diagnose measured failures?
5. Does it satisfy a competition requirement?
6. Does it enable a legitimate competition submission?

If none applies, do not implement it.

## Competition Integrity and Architecture
- Follow Kaggle rules, `https://ple-bench.com/competition/guide`, `https://ple-bench.com/competition/agents`, and the pinned `google-research/ple` kit, docs, and samples (see `docs/COMPETITION_REQUIREMENTS.md`).
- Keep the standalone competition harness (`serve.py`, `taskbridge.py`, `pitts/engine.py`, `requirements.txt`, `submission.yaml`) independent of `lab/`, storage, and researcher intervention.
- Use small typed functions, standard library first, vanilla browser assets, and structured subprocess arguments.
- Zero paid spend ($0.000 authorized) unless explicitly authorized by the researcher. Never commit API keys, gated data, traces, weights, or run folders.
- Never seek hidden answers, hard-code task solutions, alter graders, manufacture official artifacts, or fabricate benchmark evidence. Only genuine `eval/run.py` exports belong in `artifacts/`.
- Do not add speculative harness architecture without a measurable reason from real development task failures. Preserve negative experimental findings.

## Verification and Git Discipline
- VVQL lives in `lab/verification.py` and `tests/`. Run `./scripts/test.sh` before commits.
- For protocol changes include `simulation`; for UI changes include `browser`; for grading/oracle changes include `engineering` and `mutation`.
- Keep `tests/support/protocol.py` byte-identical to the pinned `google-research/ple` `kit/protocol.py`.
- Never allow user-supplied shell flags or transfer research records into simulator fixtures.
- Update `docs/TEST_TRACEABILITY.md`, `docs/QUALIFICATION.md`, and `docs/IMPLEMENTATION_STATUS.md` with measured results and blocked checks separately. No test profile authorizes spending.
- Review diffs, commit each tested milestone separately, and never force-push, publish, or auto-submit.
