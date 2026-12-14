# Reproducing a competition experiment

Use the five existing destinations. Run `./scripts/setup.sh` and `./scripts/start.sh` from this branch on Linux. The server listens on loopback. The research database is private to the local lab. The standalone entry never imports it.

## First review without credentials

1. Open **Evaluation** and choose **Synthetic · repair control**. Expand the question and edit the hypothesis, limitations and acceptance rule before registration. Choose one to five trials. Register and run the pair.
2. In **Results**, inspect **Registered design and provenance** and **Task evidence and measurements**. Each trial applies zero or one repair to identical inputs. The real candidate selector receives a scripted correction. Its verifier uses cubic metres. A separate grader checks the returned bytes against 20 × 15 × 8 cubic decimetres and unit L.
3. Expand **Paired task differences**. The conversion case changes from 0 to 1. The resistant case remains at 0. The already correct case remains at 1. Expect means 1/3 and 2/3 and a paired difference of +1/3. The controls are dependent variants of one problem. They test whether a correction is accepted and a known failure retained. They provide no model accuracy or PLE estimate.
4. Use **Add research observation**. Link a particular run and task to the observed finding. Record suspected causes separately, including uncertainty, contrary evidence and scope. Reviewers can add separate case notes. Attribution is self-reported. No approval is implied. Assessments are author statements. Synthetic observations do not count towards Stage 1.
5. Choose **Reproduce experiment**. Replay checks the source and environment, creates a child design and executes it under fresh identifiers. The earlier trial remains available. Compare the raw tasks before accepting an aggregate.
6. Read **Export preview and privacy**. Download one registered experiment or the complete research record. Unzip in a new directory and run `sha256sum -c checksums.sha256`. Read the README and CSV files. The archive is a restricted projection of the database. It omits private design text, analyst prose, settings, local paths, commands, files and raw evaluator output. Inspect the original wording and commands on the trusted lab host. Model identifiers and dataset revisions in development exports use equality hashes, which are not anonymization. Complete export includes all run metadata and the registered analyses. The legacy notes export is a separate private document that includes the user's text. Never put secrets or gated task text into notes.

## Development controls

In **Setup**, verify dataset access and configure an independently authorized, isolated, unmetered agent and judge as in [local setup](LOCAL_SETUP.md). Probe both gates. A probe confirms a particular tool response only. In **Evaluation** select the public tasks and execution budget, set the operation to evaluate and choose the development study template. Registration runs preflight. With an accepted design, execute minimal and PITTS through separate reviewed preflights for each trial. Repetitions require separate starts. The evaluator's `--trials` controls concurrent tasks. It does not specify scientific repetitions. Unregistered runs remain exploratory.

The independent variable is the complete entry for development, or one bounded repair for the synthetic control. No separate architectural effects can be inferred from minimal versus PITTS. The lab records source-file hashes for both implementations, the frozen dependency lock where available, platform and Python dependencies. These local hashes are distinct from Google's manifest digest. The model names, ports and judge settings identify declared configuration only. Weight revisions, quantization, hardware placement, billing and unreported task operations remain unknown. The pinned evaluator obtains the latest gated dataset. Automatic exact development replay is blocked while the dataset and model builds cannot be guaranteed. Use a new study for a replication under changed conditions.

Each registered attempt counts, including cancellation or infrastructure failure. Pair by task ID and within-arm execution order. A missing, failed, duplicate, unmeasured or incompatible attempt withholds the comparison. Repeated trials show the sample standard deviation of per-trial mean differences. Relative change is undefined at a zero baseline. Summed task seconds can exceed wall time under concurrency. The token comparison requires complete input and output measurements in both arms and retains ties. No missing usage is priced at zero. No billed-cost scatter plot is available without prices and measured spending.

Local results report the denominator for the selected cohort. The official artifact score uses all 29 tasks, with zero for unusable artifacts. PITTS withholds an official estimate without actual grading. It never substitutes a selected-task mean for a full development result. The separate legacy chart shows descriptive previews and can omit unsuccessful runs. Use the registered analysis and the run history to investigate attrition.

## Integrity and exclusions

A SQLite transaction writes each terminal record and SHA-256 seal together. Reads compare the stored bytes, namespace and ID against seals. A mismatch stops analysis. Recover from an independent trusted backup. Legacy rows predating this migration have no retrospective proof. Running records are mutable until termination. An administrator able to change both tables can defeat these checks. Keep backups outside the repository. The workflow assumes one local lab process.

The five rubric rows show links to researcher observations on matched development studies. They require human review. Follow the unresolved items in [competition requirements](COMPETITION_REQUIREMENTS.md) and use official tools on the exact submission commit. No export from Results can replace Google's artifact exporter.

Re-run `./scripts/test.sh offline tests/test_evidence.py::test_roundtrip`, `./scripts/test.sh browser`, `./scripts/test.sh qualification` and `./scripts/test.sh mutation`. The browser journey uses a temporary database. No real inference, private competition data or API keys are needed.

[View the scripted comparison in Chromium](evidence/paired-study.png).
