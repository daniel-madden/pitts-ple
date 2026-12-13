# PITTS Engineering Lab

**Proof-Informed Task Transformation System**

A local engineering workspace for editable 3D projects, model-free calculations and verification research. Google’s Physical-Engineering’s Last Exam (PLE) is the first competition integration.

## Run locally

On Linux with Git, Python 3.12+ and uv, run `./scripts/setup.sh` then `./scripts/start.sh`. Open http://127.0.0.1:8765. See [local setup](docs/LOCAL_SETUP.md) and [implementation status](docs/IMPLEMENTATION_STATUS.md).

## Engineering workspace

Start with the editable beam study or choose an example. Inspect geometry, assign nominal densities, check quantities and export a dimensioned drawing. See the [workstation guide](docs/WORKSTATION.md) for limitations and [screenshot](docs/evidence/workstation.png). Run `PITTS_DISABLE_PLE=1 ./scripts/start.sh` for the engineering-only distribution.

## Verification Lab

Choose **Research**, then open **Test Lab** for VVQL. Run Quick smoke or select a reproducible PEQB scenario. Use `./scripts/test.sh` for the credential-free offline suite. See [Testing](docs/TESTING.md), [Qualification](docs/QUALIFICATION.md) and [Traceability](docs/TEST_TRACEABILITY.md). Internal results are separate from PLE measurements.

## Overview

PITTS investigates whether artificial intelligence systems can perform complex engineering tasks more reliably through explicit architectural controls rather than improvements to the underlying foundation model alone.

Modern language models demonstrate considerable reasoning capabilities, yet frequently fail when confronted with interconnected engineering documents, conflicting requirements, physical constraints, mathematical calculations, and complex deliverable specifications.

PITTS approaches this problem by separating solution generation from verification, constraint management, candidate preservation, and acceptance.

The model proposes. The architecture verifies. Identified discrepancies inform targeted correction.

## Research Hypothesis

Engineering intelligence can be improved without modifying the underlying language model by externalizing evidence management, constraint verification, deterministic computation, candidate preservation, and bounded recursive correction into a structured computational architecture.

This hypothesis is subject to experimental validation.

PITTS does not assume that additional architectural complexity produces better outcomes. Every intervention must justify its existence through measurable improvements in reliability, performance, efficiency, or reproducibility.

## Design Principles

- Evidence before assertion.
- Requirements before synthesis.
- Feasibility before optimization.
- Verification before acceptance.
- Deterministic computation where appropriate.
- Explicit uncertainty rather than fabricated certainty.
- Preservation of the best available candidate.
- Bounded recursion rather than indefinite reflection.
- Measurable performance rather than architectural assumptions.
- Reproducibility before scientific claims.

## Architecture

PITTS consists of two independently operable components.

### PITTS Core

A lightweight autonomous engineering agent harness compatible with the official PLE evaluation protocol.

Its experimental architecture includes:

- Task-scoped evidence management.
- Explicit constraint tracking.
- Engineering planning.
- Model-driven solution synthesis.
- Deterministic verification.
- Targeted recursive repair.
- Candidate preservation.
- Resource-aware optimization.
- Deliverable validation.

### PITTS Lab

A local graphical research workstation for configuring, executing, observing, and evaluating engineering agents.

Planned capabilities include:

- Guided environment configuration.
- Public development task discovery.
- Local and remote model configuration.
- Baseline and experimental harness execution.
- Live execution monitoring.
- Experiment management.
- Performance and resource analysis.
- Failure analysis.
- Scientific reporting.
- Competition submission validation.

The competition harness must operate independently of the research interface.

## Competition

PITTS is being developed for Google — Agent Harness on Physical-Engineering's Last Exam, hosted on Kaggle.

PLE evaluates autonomous agents across four engineering disciplines:

- Structural engineering.
- Civil engineering.
- Electrical engineering.
- Mechanical engineering.

The benchmark contains 29 public development tasks and 56 hidden evaluation tasks.

Development will prioritize the official evaluation protocol, reproducible experiments, legitimate task-solving ability, and performance-cost efficiency.

## Experimental Methodology

The initial research program will compare an official baseline harness against incrementally modified PITTS configurations.

Experiments will investigate:

1. Explicit requirement and constraint tracking.
2. Deterministic engineering verification.
3. Targeted recursive correction.
4. Candidate preservation and regression prevention.
5. Adaptive reasoning and resource allocation.
6. Cross-model generalizability.

Experiments will use comparable task cohorts, model configurations, grading methods, and resource budgets.

Negative results will be retained as legitimate scientific findings.

Synthetic demonstrations will remain explicitly separated from official benchmark measurements.

## Development Philosophy

PITTS is intended to remain simple, portable, observable, and reproducible.

The project prioritizes a functioning end-to-end workflow over feature count.

Local development should support authorized self-hosted models and personal model APIs where permitted by competition rules. No paid inference operation should occur without explicit authorization.

The official Google evaluation kit remains the authoritative source for competition validation and artifact generation.

## Competition Integrity

PITTS will not attempt to access hidden tasks, manipulate evaluation artifacts, exploit graders, bypass network restrictions, or hard-code benchmark solutions.

Restricted competition data and credentials will not be committed to this repository.

All scientific claims must be supported by actual measured evidence.

## Project Status

**Early development.**

No official benchmark performance claims are made at this stage.

Implementation status, experimental findings, limitations, and competition readiness will be documented as development progresses.

## Official Resources

- [Kaggle Competition](https://www.kaggle.com/competitions/physical-engineerings-last-exam)
- [Official PLE Repository](https://github.com/google-research/ple)
- [PLE Benchmark](https://ple-bench.com/)
- [Technical Competition Guide](https://ple-bench.com/competition/guide)
- [Hugging Face Development Dataset](https://huggingface.co/datasets/google/physical-engineerings-last-exam)
- [PLE Research Paper](https://arxiv.org/abs/2610.30537)

## License

Apache License 2.0.

Competition data, third-party software, and pretrained models remain subject to their respective licenses and access requirements.

## Author

Daniel Madden

---

*Intelligence proposes. Architecture verifies. Evidence determines acceptance.*
