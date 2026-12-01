# Verification reference

- `docs/design_inputs.md` records RobotArm design decisions that still need physical targets and evidence. Joint arrangement determines which kinematics and tests apply.
- `docs/requirements.md` specifies the 200 mm cube, 200 g payload and evidence required for the printable arm, electronics, BOM and FEA.
- The approved scope and requirement-to-check mapping live in `config/verification.json`. The hash in `config/requirements.sha256` records which plan was reviewed.
- `scripts/run_ci.py` is the local and hosted entry point. Run `selftest` before project stages. Run `full` for a fresh execution. Use `audit` for retained results after a full run.
- `scripts/ci_support.py` provides common evidence, command, and result validation.
- `tests/test_ci_runner.py` and `tests/test_workflow.py` exercise failure controls and complete command flows with temporary project fixtures.
- `results/ci_summary.json` describes the last project audit or full run, while `results/selftest_summary.json` holds test-system-only output. Timestamped snapshots sit under `results/runs/`.
- `logs/` retains stdout, stderr, exit status, and timing for each command.
- `scripts/package_project.py` hashes static inputs and checks the ZIP.
- Modify criteria through a documented plan revision and regenerate dependent evidence. A PASS from a test-system check says only that its own tests worked. Record measured results as observations and keep absent observations BLOCKED.
