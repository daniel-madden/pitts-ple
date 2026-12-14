# PITTS — PLE Competition Harness

**Proof-Informed Task Transformation System**

PITTS is an autonomous engineering agent harness and local competition evaluation lab built exclusively for **Google — Agent Harness on Physical-Engineering's Last Exam (PLE)** on Kaggle (working submission deadline: **January 5, 2027, 23:59 UTC**).

No general-purpose CAD or engineering workstation features are developed in this repository. The archived workstation prototype lives on branch `archive/engineering-workstation`.

## Quick Start (CachyOS / Linux)

Install once (requires `git`, `python3` 3.12+, and `uv`; optional `docker` and `harbor==0.20.0` for official evaluation):

```bash
git clone https://github.com/daniel-madden/pitts-ple.git
cd pitts-ple
./scripts/setup.sh
```

Launch PITTS:

```bash
./scripts/start.sh
```

`./scripts/start.sh` checks for fast-forward updates on a clean tracked branch (with automatic offline fallback), synchronizes frozen dependencies, starts the local competition server on `http://127.0.0.1:8765`, and opens the browser automatically when a desktop session is active (set `PITTS_NO_BROWSER=1` or `PITTS_OFFLINE=1` to skip browser launch or update checks).

See [local setup](docs/LOCAL_SETUP.md), [competition requirements](docs/COMPETITION_REQUIREMENTS.md), and [implementation status](docs/IMPLEMENTATION_STATUS.md).

## Competition Interface (Five Destinations)

1. **Setup** — Host prerequisites (Docker, Harbor, pinned `google-research/ple`), Hugging Face dataset authentication, agent/judge model profiles, and execution authorization ($0.000 paid spend default).
2. **Evaluation** — Preflight and run Google's unchanged `minimal` baseline and PITTS against permitted public development tasks, plus the offline synthetic cistern smoke check.
3. **Results** — Measured scores, runtimes, token counts, matched comparisons, run history, and the evidence notebook with Markdown/CSV export.
4. **Test Lab** — Existing VVQL offline regression, protocol simulation, PEQB synthetic oracles, browser walkthrough, and mutation testing.
5. **Submission** — Repository inspection, official `kit validate` and `kit artifacts` checks, sponsored `submission.yaml` target generator, and writeup evidence checklist.

The standalone competition harness (`serve.py`, `taskbridge.py`, `pitts/engine.py`, `requirements.txt`, `submission.yaml`) runs independently of `lab/`.

## App screenshots

Try this walkthrough without credentials or paid inference. The examples use scripted responses and produce no official PLE scores.

![Evaluation form with the synthetic repair study selected and one trial per arm](docs/evidence/evaluation-design.png)

*In **Evaluation**, choose **Register and run synthetic pair** to compare the same three cistern cases with and without a repair attempt.*

![Results table showing the conversion case improving from 0 to 1, the resistant case staying at 0 and the correct case staying at 1](docs/evidence/experiment-results.png)

*In **Results**, expand **Paired task differences** to see where the repair helped. It fixed the unit conversion, left the resistant case unresolved and preserved the correct answer.*

![Test Lab showing seven passed tests with Quick smoke selected and official runtime unverified](docs/evidence/test-lab-quick.png)

*In **Test Lab**, select **Quick smoke** and click **Run selection**. All seven checks passed in this run. The coverage figures apply only to those checks.*

See [the reproducible research workflow](docs/RESEARCH_EVIDENCE.md) for the paired synthetic demonstration, controlled development plans, evidence archives and limitations.

## Verification

```bash
./scripts/test.sh            # Ruff check + offline VVQL suite (0 spend)
./scripts/test.sh browser    # Chromium walkthrough of all five destinations
./scripts/upstream.sh        # Clone/verify pinned google-research/ple and validate config
./scripts/entry.sh           # Stage standalone harness commit and run kit validate
```

## Staged Experimental Plan

1. **Stage A**: One genuine baseline run (`sample_submissions/minimal`) on a representative public development task.
2. **Stage B**: One matched PITTS run on the same task, model, judge, and budget.
3. **Stage C**: Representative tasks across all four disciplines (Structural, Civil, Electrical, Mechanical).
4. **Stage D**: Controlled harness ablations targeting observed failures (score and cost frontier).
5. **Stage E**: Full 29-task public development set evaluation.
6. **Stage F**: Cross-model evaluation across eligible Google-sponsored models.
7. **Stage G**: Final configuration selection, genuine `eval/run.py` `artifacts/` generation, and Kaggle Writeup.

## Official Resources

- [Kaggle Competition](https://www.kaggle.com/competitions/physical-engineerings-last-exam)
- [Official PLE Repository](https://github.com/google-research/ple)
- [Competition Guide](https://ple-bench.com/competition/guide)
- [Instructions for Coding Agents](https://ple-bench.com/competition/agents)
- [Hugging Face Development Dataset](https://huggingface.co/datasets/google/physical-engineerings-last-exam)
- [PLE Research Paper](https://arxiv.org/abs/2610.30537)

## License

Apache License 2.0. See [LICENSE](LICENSE).
