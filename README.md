# RobotArm v1

This repository is the starting point for a two degree of freedom robotic arm operating within a 200 × 200 × 200 mm cube and carrying a 200 g payload. The joint axes, mounting, actuators, power, and operating limits will be specified before numerical or physical acceptance is claimed.

The design decisions still needed are tracked in `docs/design_inputs.md`. Start with joint arrangement, then reach and payload, and only then size parts and select actuators.

The verification framework was adapted from [alaiedrivegpt-png/test v1](https://github.com/alaiedrivegpt-png/test/tree/f0de2cf7310b5e7470b030cf3984fa37c398f59c). The ten current requirements and their concrete next actions are recorded in `config/verification.json`. They report BLOCKED until their verification evidence is implemented.

## Setup

Python 3.12 is used in the hosted workflow. From this directory:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.lock
.venv/bin/python scripts/run_ci.py --mode selftest
.venv/bin/python scripts/run_ci.py --mode full
```

The standard-library checks require no third-party packages. Install and pin extra packages only when the project-specific stages require them. On Linux, CAD or solver stages may also need system packages. Specify those in the hosted workflow when adding the corresponding stages.

See `docs/software.md` for the source branch's tested CAD, meshing, solver, and report software.

The current design plan gives `full` a BLOCKED verdict and exit 2. A healthy `selftest` exits 0, while full project acceptance is reported separately. A configured failure exits 1, and an invalid/missing execution result exits 3.

## Configure for a project

1. Revise stable requirement IDs and descriptions under `requirements` in `config/verification.json`.
2. For each automated stage, set `id`, `command` (an argument array), `inputs` (relative source and data paths), and `requirements`. Use `{python}` for the same Python interpreter as the CI runner. Optionally set `timeout_s`.
3. For measured or inspected gates, add a record name mapped to requirement IDs under `physical_records`, then enter genuine records in `config/physical_acceptance.json`.
4. Unimplemented requirements belong in `pending_requirements` with an explicit next action. Remove each pending entry when its automated or physical check is ready.
5. After reviewing the new plan, freeze it with `python3 scripts/freeze_requirements.py` and commit both files.
6. Run `python3 scripts/run_ci.py --mode full` to produce fresh results. Use `--mode audit` to verify retained stage results against their original inputs, without rerunning the stage. The test-system check always runs.
7. Inspect `results/ci_summary.json`, `results/requirement_matrix.md`, `results/next_iteration.md`, and the timestamped log. Local `results/` and `logs/` are generated and excluded from Git.

A stage is launched from the repository root with `CI_RESULT_PATH` pointing to a unique JSON file. It must write that exact path. Its result needs `execution_complete: true`, a nonempty `checks` list, and `input_hashes` containing each configured input. Every check has a unique `id`, mapped `requirements`, `status` of `PASS`, `FAIL`, `BLOCKED`, or `ERROR`, and a `message`. A nonpassing check needs `next_action`. If it names `evidence`, the evidence path must occur in `input_hashes` or `artifact_hashes`. Relative paths refer to repository files. The runner rejects missing, unrefreshed, or altered evidence.

Physical records with `PASS` need `operator`, `date`, and a nonempty `evidence_files` list of existing repository files. A missing record is `BLOCKED`. Humans remain responsible for the accuracy of actual measurements.

## Distribute a snapshot

```bash
python3 scripts/package_project.py --freeze --manifest-only
python3 scripts/run_ci.py --mode audit
python3 scripts/package_project.py --freeze --output ../project-snapshot.zip
python3 scripts/package_project.py --verify
```

The manifest covers committed-style static inputs, while generated logs and results are excluded. The archive contains those generated records too if they exist when packaged. The ZIP's CRC and static file digests are checked. Commit the static inputs before making an archive.

## Source and scope

The original v1 framework provided command capture, source hashes, four-way status reporting, negative controls, a requirements matrix, GitHub Actions feedback, a frozen archive, and a short AI reference. This migration rewrites the runner and packaging code for configurable project stages. Beam geometry, physical loads, vendor data, CAD solids, FEA acceptance limits, and reports are deliberately absent. Project-specific dependencies and solver stages are added when RobotArm's design and criteria are defined.
