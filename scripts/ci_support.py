"""Shared checks, evidence validation and process logging."""

import hashlib
import json
import os
import subprocess
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path


EXIT_CODES = {"PASS": 0, "FAIL": 1, "BLOCKED": 2, "ERROR": 3}


def now():
    return datetime.now(timezone.utc).isoformat()


def sha256(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def write_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, mode="w", delete=False) as stream:
        try:
            json.dump(value, stream, indent=2, allow_nan=False)
            stream.write("\n")
        except BaseException:
            Path(stream.name).unlink(missing_ok=True)
            raise
    os.replace(stream.name, path)


def project_path(root, name):
    root = Path(root).resolve()
    if not isinstance(name, str) or not name.strip() or Path(name).is_absolute():
        raise ValueError(f"Expected a relative project path, got {name!r}")
    path = (root / name).resolve()
    if not path.is_relative_to(root):
        raise ValueError(f"Evidence path escapes project: {name}")
    return path


def check(identifier, requirements, status, message, *, category="artifact",
          observed=None, criterion=None, next_action="", evidence=None):
    if status not in EXIT_CODES:
        raise ValueError(f"Unknown status: {status}")
    return dict(id=identifier, requirements=list(requirements), status=status,
                message=message, category=category, observed=observed,
                criterion=criterion, next_action=next_action, evidence=list(evidence or []))


def audit_hashes(root, expected):
    if not isinstance(expected, dict) or not expected:
        return ["No provenance hashes recorded."]
    issues = []
    for name, digest in expected.items():
        try:
            path = project_path(root, name)
            if not path.is_file():
                issues.append(f"Missing: {name}")
            elif sha256(path) != digest:
                issues.append(f"Changed: {name}")
        except (OSError, ValueError) as exc:
            issues.append(str(exc))
    return issues


def result_revision(path):
    path = Path(path)
    if path.is_file():
        stat = path.stat()
        return stat.st_mtime_ns, stat.st_size
    return None


def require_fresh_result(path, before):
    after = result_revision(path)
    if after is None:
        raise ValueError(f"Required result file was not produced: {path}")
    if before == after:
        raise ValueError(f"Command did not refresh its result file: {path}")
    return after


def run_command(command, root, log, *, env=None, timeout=1800):
    start = time.monotonic()
    started = now()
    print(f"START {started} {json.dumps(command)}", file=log, flush=True)
    error = None
    try:
        proc = subprocess.run(command, cwd=root, env=env, capture_output=True,
                              timeout=timeout, text=True, errors="replace")
        stdout, stderr, code = proc.stdout, proc.stderr, proc.returncode
    except subprocess.TimeoutExpired as exc:
        stdout, stderr, code, error = exc.stdout or b"", exc.stderr or b"", 124, "Command timed out."
        stdout, stderr = stdout.decode(errors="replace"), stderr.decode(errors="replace")
    except OSError as exc:
        stdout, stderr, code, error = "", str(exc), 127, "Command could not be executed."
    elapsed = time.monotonic() - start
    print(f"STDOUT\n{stdout}\nSTDERR\n{stderr}\nEXIT {code} ({elapsed:.3f}s)", file=log, flush=True)
    return dict(command=command, started_at=started, finished_at=now(), duration_s=elapsed,
                returncode=code, execution_error=error, stdout=stdout, stderr=stderr)


def summarize_checks(checks):
    counts = {s: sum(c["status"] == s for c in checks) for s in EXIT_CODES}
    verdict = next((s for s in ("ERROR", "FAIL", "BLOCKED", "PASS") if counts[s]), "BLOCKED")
    return counts, verdict, EXIT_CODES[verdict]


def read_result(root, relative, required_requirements, required_inputs=()):
    data = json.loads(project_path(root, relative).read_text())
    checks = data.get("checks")
    if not isinstance(checks, list) or not checks:
        raise ValueError("Missing checks in stage result")
    seen, covered = set(), set()
    for row in checks:
        if not isinstance(row, dict) or row.get("status") not in EXIT_CODES or not row.get("id"):
            raise ValueError("Malformed check")
        if row["id"] in seen:
            raise ValueError(f"Duplicate check ID: {row['id']}")
        seen.add(row["id"])
        reqs = row.get("requirements")
        if not isinstance(reqs, list) or not reqs:
            raise ValueError("Unmapped check")
        covered.update(reqs)
        if row["status"] != "PASS" and not row.get("next_action"):
            raise ValueError(f"Check {row['id']} lacks next action")
    missing = set(required_requirements) - covered
    if missing:
        raise ValueError(f"Missing requirement coverage: {sorted(missing)}".lower())
    if covered - set(required_requirements):
        raise ValueError("Undeclared requirements in stage result")
    inputs = data.get("input_hashes", {})
    if set(required_inputs) - set(inputs):
        raise ValueError("Missing declared inputs from provenance")
    issues = audit_hashes(root, inputs)
    artifacts = data.get("artifact_hashes", {})
    if not isinstance(artifacts, dict):
        raise ValueError("Malformed artifact hashes")
    if artifacts:
        issues.extend(audit_hashes(root, artifacts))
    for row in checks:
        for path in row.get("evidence", []):
            if path not in inputs and path not in artifacts:
                issues.append(f"Evidence lacks a hash: {path}")
    if issues or data.get("execution_complete") is not True:
        raise ValueError("; ".join(issues) or "Incomplete stage execution")
    return data


def validate_record(root, record):
    if record is None:
        return "BLOCKED", "Physical evidence is pending."
    if not isinstance(record, dict) or record.get("status") not in ("PASS", "FAIL", "BLOCKED"):
        return "ERROR", "Invalid physical observation."
    if record["status"] != "PASS":
        return record["status"], record.get("note") or "Physical qualification is outstanding."
    evidence = record.get("evidence_files")
    if not record.get("operator") or not record.get("date") or not isinstance(evidence, list) or not evidence:
        return "BLOCKED", "A pass requires an operator, date and evidence files."
    if not all(project_path(root, p).is_file() for p in evidence):
        return "ERROR", "A physical evidence file is missing."
    return "PASS", "Operator, date and supporting files recorded."
