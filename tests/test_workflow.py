"""Run the public commands against disposable requirements and observations."""

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

SOURCE = Path(__file__).resolve().parents[1]
PRODUCER = """import hashlib, json, os
from pathlib import Path
source = Path('producer.py')
status = os.environ.get('FIXTURE_STATUS', 'PASS')
Path(os.environ['CI_RESULT_PATH']).write_text(json.dumps({
    'execution_complete': True,
    'input_hashes': {'producer.py': hashlib.sha256(source.read_bytes()).hexdigest()},
    'checks': [{'id': 'observed', 'requirements': ['SAMPLE'], 'status': status,
                'message': 'Fixture outcome', 'next_action': 'Inspect fixture' if status != 'PASS' else ''}]
}))
"""


class WorkflowTests(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name) / "project"
        for folder in ("scripts", "config", "tests"):
            (self.root / folder).mkdir(parents=True)
        for path in (SOURCE / "scripts").glob("*.py"):
            shutil.copy(path, self.root / "scripts")
        shutil.copy(SOURCE / "tests/test_ci_runner.py", self.root / "tests")
        (self.root / "producer.py").write_text(PRODUCER)
        self.plan = {"requirements": {"SAMPLE": "Sample check"},
                     "stages": [{"id": "sample", "command": ["{python}", "producer.py"],
                                 "inputs": ["producer.py"], "requirements": ["SAMPLE"]}],
                     "physical_records": {}}
        self.freeze_plan()

    def freeze_plan(self):
        path = self.root / "config/verification.json"
        path.write_text(json.dumps(self.plan))
        (self.root / "config/requirements.sha256").write_text(hashlib.sha256(path.read_bytes()).hexdigest() + "\n")

    def cli(self, script, *args, expected=0, **env):
        proc = subprocess.run([sys.executable, "scripts/" + script, *args], cwd=self.root,
                              env=dict(os.environ, **env), capture_output=True, text=True)
        self.assertEqual(proc.returncode, expected, proc.stdout + proc.stderr)

    def ci(self, mode, expected=0, **env):
        self.cli("run_ci.py", "--mode", mode, expected=expected, **env)
        name = "selftest_summary" if mode == "selftest" else "ci_summary"
        return json.loads((self.root / f"results/{name}.json").read_text())

    def test_full_audit_and_changed_input(self):
        full = self.ci("full")
        self.assertEqual(full["requirements"], {"SAMPLE": "PASS"})
        self.assertEqual(self.ci("audit")["stage_results"], full["stage_results"])
        (self.root / "producer.py").write_text(PRODUCER + "\n")
        self.ci("audit", expected=3)

    def test_rejects_modified_retained_result(self):
        result = self.ci("full")["stage_results"]["sample"]["path"]
        with (self.root / result).open("a") as f:
            f.write(" ")
        self.ci("audit", expected=3)

    def test_empty_plan_and_selftest_verdicts(self):
        self.plan.update(requirements={}, stages=[])
        self.freeze_plan()
        self.assertEqual(self.ci("full", expected=2)["engineering_release"], "BLOCKED")
        self.assertEqual(self.ci("selftest")["engineering_release"], "NOT_EVALUATED")

    def test_pending_requirement_has_visible_blocked_action(self):
        self.plan.update(stages=[], pending_requirements={"SAMPLE": "Define the arm architecture."})
        self.freeze_plan()
        summary = self.ci("full", expected=2)
        self.assertEqual(summary["requirements"], {"SAMPLE": "BLOCKED"})
        self.assertEqual(summary["checks"][-1]["next_action"], "Define the arm architecture.")

    def test_solver_exit_zero_cannot_override_failure(self):
        self.assertEqual(self.ci("full", expected=1, FIXTURE_STATUS="FAIL")["engineering_release"], "FAIL")

    def test_missing_fresh_output_invalidates_prior_success(self):
        self.ci("full")
        (self.root / "producer.py").write_text("pass\n")
        self.ci("full", expected=3)
        self.ci("audit", expected=3)

    def test_physical_record_requires_evidence(self):
        self.plan.update(stages=[], physical_records={"inspection": ["SAMPLE"]})
        self.freeze_plan()
        path = self.root / "config/physical_acceptance.json"
        path.write_text("{}")
        self.ci("full", expected=2)
        path.write_text(json.dumps({"inspection": {"operator": "Sample", "date": "2000-01-01",
                        "status": "PASS", "evidence_files": ["measurement.txt"]}}))
        self.ci("audit", expected=3)
        (self.root / "measurement.txt").write_text("sample measurement")
        verified = self.ci("audit")
        self.assertIn("measurement.txt", verified["input_hashes"])

    def test_requirement_baseline_change_is_reported(self):
        self.plan["requirements"]["EXTRA"] = "New requirement"
        (self.root / "config/verification.json").write_text(json.dumps(self.plan))
        self.ci("full", expected=3)
        self.freeze_plan()
        self.ci("full", expected=3)  # Registered requirement still lacks a check.

    def test_package_detects_missing_changed_and_unlisted_static_files(self):
        archive = self.root.parent / "snapshot.zip"
        self.cli("package_project.py", "--freeze", "--output", str(archive))
        with zipfile.ZipFile(archive) as z:
            self.assertIsNone(z.testzip())
            self.assertIn("project/MANIFEST.sha256", z.namelist())
        self.cli("package_project.py", "--verify")
        (self.root / "unlisted.txt").touch()
        self.cli("package_project.py", "--verify", expected=1)
        (self.root / "unlisted.txt").unlink()
        (self.root / "producer.py").write_text("changed")
        self.cli("package_project.py", "--verify", expected=1)
        (self.root / "producer.py").unlink()
        self.cli("package_project.py", "--verify", expected=1)
