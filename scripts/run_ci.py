"""Run the infrastructure checks, audit retained evidence, or execute all stages."""

import argparse
import json
import os
import platform
import re
import sys
import uuid
from pathlib import Path

from ci_support import (
    audit_hashes, check, now, project_path, read_result,
    require_fresh_result, run_command, sha256, summarize_checks, validate_record, write_json,
)

CONFIG = "config/verification.json"
BASELINE = "config/requirements.sha256"
CORE = ["scripts/run_ci.py", "scripts/ci_support.py"]


def read_config(root):
    cfg = json.loads((root / CONFIG).read_text())
    reqs, stages, physical = (cfg[k] for k in ("requirements", "stages", "physical_records"))
    pending = cfg.get("pending_requirements", {})
    if not isinstance(reqs, dict) or not isinstance(stages, list) or not isinstance(physical, dict) or not isinstance(pending, dict):
        raise ValueError("Invalid verification configuration")
    if set(pending) - set(reqs) or any(not isinstance(action, str) or not action.strip() for action in pending.values()):
        raise ValueError("Pending requirements need registered IDs and next actions")
    if any(not isinstance(title, str) or not title.strip() for title in reqs.values()):
        raise ValueError("Every requirement needs a title")
    for key in [*reqs, *physical, *(s["id"] for s in stages)]:
        if not isinstance(key, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", key):
            raise ValueError(f"Invalid identifier: {key!r}")
    if len(stages) != len({s["id"] for s in stages}):
        raise ValueError("Duplicate stage identifier")
    coverage = set(pending)
    for mapping in [*physical.values(), *(s["requirements"] for s in stages)]:
        if not isinstance(mapping, list) or not mapping or set(mapping) - set(reqs):
            raise ValueError(f"Invalid requirement mapping: {mapping}")
        coverage.update(mapping)
    if coverage != set(reqs):
        raise ValueError(f"Unmapped requirements: {sorted(set(reqs) - coverage)}")
    for stage in stages:
        if set(stage["requirements"]) & set(pending):
            raise ValueError("A pending requirement must be removed from pending when its stage is configured")
        command, inputs = stage["command"], stage["inputs"]
        if not isinstance(command, list) or not command or not all(isinstance(x, str) for x in command):
            raise ValueError("Stage command must be an argument list")
        if not isinstance(inputs, list) or not inputs:
            raise ValueError("List stage source and data files in inputs")
        for name in inputs:
            project_path(root, name)
        timeout = stage.get("timeout_s", 1800)
        if type(timeout) is not int or timeout <= 0:
            raise ValueError("Stage timeout must be a positive integer in seconds")
    return cfg


def unit_check(root, log):
    command = [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-p", "test_*.py", "-v"]
    run = run_command(command, root, log, timeout=600)
    output = run["stdout"] + run["stderr"]
    counts = re.findall(r"^Ran (\d+) tests? in ", output, re.MULTILINE)
    count = int(counts[-1]) if counts else 0
    ok = run["returncode"] == 0 and count > 0 and "test_ci_runner." in output
    return check("test_system", [], "PASS" if ok else "ERROR", "Unit and fault injection tests",
                 observed=count, criterion="Discovery runs the CI controls and exits successfully",
                 next_action="" if ok else "Review unittest output in the run log.")


def stage_checks(root, stage, mode, run_dir, previous, log):
    sid = stage["id"]
    inputs = sorted(set([CONFIG, *CORE, *stage["inputs"]]))
    snapshot = {name: sha256(project_path(root, name)) for name in inputs}
    if mode == "full":
        result_path = run_dir / (sid + ".json")
        command = [sys.executable if x == "{python}" else x for x in stage["command"]]
        env = dict(os.environ, CI_RESULT_PATH=str(result_path))
        before = None  # Each invocation owns a new results directory.
        run = run_command(command, root, log, env=env, timeout=stage.get("timeout_s", 1800))
        if run["execution_error"] or run["returncode"] not in (0, 1, 2):
            raise ValueError(f"Stage exited {run['returncode']}. See the run log.")
        require_fresh_result(result_path, before)
        relative = result_path.relative_to(root).as_posix()
    else:
        entry = previous.get(sid)
        if not entry:
            raise ValueError("No retained full run for this stage. Execute full mode.")
        relative = entry["path"]
        if entry["inputs"] != snapshot or sha256(project_path(root, relative)) != entry["sha256"]:
            raise ValueError("Retained result or its inputs changed. Execute full mode.")
    data = read_result(root, relative, stage["requirements"], stage["inputs"])
    rows = [dict(row, id=f"{sid}/{row['id']}") for row in data["checks"]]
    if mode == "full":
        if run["returncode"] and run["returncode"] != summarize_checks(rows)[2]:
            raise ValueError("Stage exit code conflicts with its check results")
        if audit_hashes(root, snapshot):
            raise ValueError("Stage inputs changed during execution")
    return rows, dict(path=relative, sha256=sha256(project_path(root, relative)), inputs=snapshot)


def execute(root, mode):
    from datetime import datetime, timezone

    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ-") + uuid.uuid4().hex[:10]
    results = root / "results"
    run_dir = results / "runs" / run_id
    run_dir.mkdir(parents=True)
    log_path = root / "logs" / (run_id + ".log")
    log_path.parent.mkdir(exist_ok=True)
    checks, requirements, index, observations = [], {}, {}, {}
    started = now()
    before = {}
    with log_path.open("w") as log:
        print(f"Started {started} | mode={mode} | Python {platform.python_version()}", file=log)
        try:
            tracked_inputs = [*CORE, CONFIG, BASELINE] + [
                p.relative_to(root).as_posix() for p in sorted((root / "tests").glob("test_*.py"))
            ]
            before = {p: sha256(root / p) for p in tracked_inputs}
            checks.append(unit_check(root, log))
            if mode != "selftest":
                if (root / BASELINE).read_text().split()[0] != before[CONFIG]:
                    raise ValueError("Verification plan differs from the frozen baseline")
                cfg = read_config(root)
                requirements = cfg["requirements"]
                if not requirements:
                    checks.append(check("configuration", [], "BLOCKED", "No requirements registered.",
                                        next_action="Register project requirements during adaptation."))
                for key, action in cfg.get("pending_requirements", {}).items():
                    checks.append(check("pending/" + key, [key], "BLOCKED",
                                        "Verification evidence has not been implemented.",
                                        next_action=action))
                previous = {}
                index_path = results / "full_index.json"
                if mode == "audit" and index_path.exists():
                    previous = json.loads(index_path.read_text())
                for stage in cfg["stages"]:
                    try:
                        rows, entry = stage_checks(root, stage, mode, run_dir, previous, log)
                        checks.extend(rows)
                        index[stage["id"]] = entry
                    except (OSError, ValueError, KeyError, TypeError) as exc:
                        checks.append(check("execution/" + stage["id"], stage["requirements"],
                                            "ERROR", str(exc), next_action="Inspect the stage log, fix inputs and rerun."))
                if cfg["physical_records"]:
                    record_path = "config/physical_acceptance.json"
                    before[record_path] = sha256(root / record_path)
                    observations = json.loads((root / record_path).read_text())
                    for key, reqs in cfg["physical_records"].items():
                        record = observations.get(key)
                        status, message = validate_record(root, record)
                        evidence = record.get("evidence_files", []) if isinstance(record, dict) else []
                        for p in evidence:
                            file = project_path(root, p)
                            if file.is_file():
                                before[p] = sha256(file)
                        checks.append(check("physical/" + key, reqs, status, message,
                                            observed=record, evidence=evidence, category="physical",
                                            next_action="" if status == "PASS" else "Review and record the physical observation."))
                if mode == "full":
                    write_json(index_path, index)
            if audit_hashes(root, before):
                raise ValueError("Sources changed during the run")
        except (OSError, ValueError, KeyError, TypeError, IndexError) as exc:
            checks.append(check("execution", [], "ERROR", str(exc),
                                next_action="Correct the recorded error and rerun."))
        for row in checks:
            print(row["status"], row["id"], row["message"], file=log)
    counts, verdict, code = summarize_checks(checks)
    matrix = {key: summarize_checks([row for row in checks if key in row["requirements"]])[1]
              for key in requirements}
    summary = dict(run_id=run_id, mode=mode, started_at=started, finished_at=now(),
                   python=platform.python_version(), hosted=os.environ.get("GITHUB_ACTIONS") == "true",
                   test_system=next((c["status"] for c in checks if c["id"] == "test_system"), "ERROR"),
                   engineering_release="NOT_EVALUATED" if mode == "selftest" else verdict,
                   counts=counts, exit_code=code, checks=checks, requirements=matrix, stage_results=index,
                   input_hashes=before,
                   log=log_path.relative_to(root).as_posix(), log_sha256=sha256(log_path))
    write_json(run_dir / "summary.json", summary)
    write_json(results / ("selftest_summary.json" if mode == "selftest" else "ci_summary.json"), summary)
    if mode != "selftest":
        matrix_lines = ["| ID | Requirement | Status |", "|---|---|---|"]
        matrix_lines.extend(f"| {k} | {requirements[k]} | {v} |" for k, v in matrix.items())
        actions = [f"- {r['id']} ({r['status']}) — {r['message']} {r['next_action']}" for r in checks if r["status"] != "PASS"]
        for name, lines in (("requirement_matrix.md", matrix_lines),
                            ("next_iteration.md", actions or ["All registered checks passed."])):
            (run_dir / name).write_text("\n".join(lines) + "\n")
            (results / name).write_text((run_dir / name).read_text())
    print(f"{mode}: {verdict} | {counts} | {summary['log']}")
    return code


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--mode", choices=["selftest", "audit", "full"], default="audit")
    args = parser.parse_args()
    sys.exit(execute(args.root.resolve(), args.mode))
