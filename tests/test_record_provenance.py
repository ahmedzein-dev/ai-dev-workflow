"""Exercise baseline CI provenance with real Git commits."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

TOOL = Path(__file__).resolve().parents[1] / "tools" / "check_record_provenance.py"
TASK = ".ai-dev-workflow/tasks/example"


class RecordProvenanceTest(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.repo = Path(self.temp.name)
        self.git("init", "-q")
        self.git("config", "user.name", "CI")
        self.git("config", "user.email", "ci@example.com")
        self.root = self.repo / TASK
        self.root.mkdir(parents=True)
        self.state = {"schema": 1, "id": "example", "status": "active", "stage": "DISCOVERY",
                      "approvals": {}, "history": []}
        self.common = self.commit(self.state)

    def git(self, *argv: str) -> str:
        return subprocess.check_output(["git", *argv], cwd=self.repo, text=True).strip()

    def commit(self, state: dict) -> str:
        (self.root / "state.json").write_text(json.dumps(state), encoding="utf-8")
        self.git("add", ".")
        self.git("commit", "-qm", "record")
        return self.git("rev-parse", "HEAD")

    def checkout(self, commit: str) -> None:
        self.git("checkout", "-q", "--detach", commit)

    def candidate(self, base: str, head: str, tree: str) -> str:
        candidate = self.git("commit-tree", tree + "^{tree}", "-p", base, "-p", head, "-m", "merge")
        self.checkout(candidate)
        return candidate

    def verify(self, base: str, head: str, candidate: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run([sys.executable, str(TOOL), "--base", base, "--head", head,
                               "--candidate", candidate, "--provenance-only"],
                              cwd=self.repo, capture_output=True, text=True)

    def approval(self, body: str) -> dict:
        approved = self.root / "approved"
        approved.mkdir(exist_ok=True)
        path = approved / "spec.v1.md"
        path.write_bytes(body.encode())
        checksum = hashlib.sha256(body.encode()).hexdigest()
        return {**self.state, "approvals": {"spec": {"version": 1, "sha256": checksum,
                                                    "snapshot": "approved/spec.v1.md"}},
                "history": [{"event": "approved", "document": "spec", "version": 1,
                             "sha256": checksum[:8]}]}

    def test_new_approval_survives_when_only_head_changed(self) -> None:
        head = self.commit(self.approval("Approved specification\n"))
        candidate = self.candidate(self.common, head, head)
        result = self.verify(self.common, head, candidate)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("approvals retained from head", result.stdout)
        self.assertEqual(self.git("status", "--porcelain"), "")

    def test_two_disjoint_changes_and_both_histories_are_preserved(self) -> None:
        left = self.commit({**self.state, "progress": {"S1": {"status": "done"}},
                            "history": [{"event": "left"}]})
        self.checkout(self.common)
        right = self.commit({**self.state, "progress": {"S2": {"status": "done"}},
                             "history": [{"event": "right"}]})
        combined = self.commit({**self.state, "progress": {"S1": {"status": "done"}, "S2": {"status": "done"}},
                                "history": [{"event": "left"}, {"event": "right"}]})
        candidate = self.candidate(left, right, combined)
        result = self.verify(left, right, candidate)
        self.assertEqual(result.returncode, 0, result.stderr)
        dropped = self.candidate(left, right, right)
        self.assertNotEqual(self.verify(left, right, dropped).returncode, 0)

    def test_conflicting_approval_refusal_reports_digests_only(self) -> None:
        left = self.commit(self.approval("first private sample\n"))
        self.checkout(self.common)
        right = self.commit(self.approval("second private sample\n"))
        candidate = self.candidate(left, right, right)
        result = self.verify(left, right, candidate)
        self.assertEqual(result.returncode, 1)
        self.assertRegex(result.stderr, r"example: approved snapshot conflicts \(base [0-9a-f]+, head [0-9a-f]+\)")
        self.assertNotIn("private sample", result.stderr)

    def test_bad_event_and_missing_snapshot_refuse(self) -> None:
        state = self.approval("Approved spec")
        head = self.commit(state)
        (self.root / "approved/spec.v1.md").unlink()
        broken = self.commit(state)
        candidate = self.candidate(self.common, head, broken)
        self.assertEqual(self.verify(self.common, head, candidate).returncode, 1)
        self.assertIn("revisions disagree", self.verify(head, self.common, candidate).stderr)

    def test_conflicting_generations_refuse(self) -> None:
        left = self.commit({**self.state, "evidence_revision": {"number": 1, "pair": ["a", None]}})
        self.checkout(self.common)
        right = self.commit({**self.state, "evidence_revision": {"number": 1, "pair": ["b", None]}})
        candidate = self.candidate(left, right, right)
        self.assertIn("evidence_revision conflicts", self.verify(left, right, candidate).stderr)

    def test_historical_snapshot_cannot_disappear_when_unreferenced(self) -> None:
        self.approval("Historical content")
        base = self.commit(self.state)
        (self.root / "approved/spec.v1.md").unlink()
        head = self.commit(self.state)
        candidate = self.candidate(base, head, head)
        self.assertIn("snapshot was altered or lost", self.verify(base, head, candidate).stderr)

    def test_clean_disjoint_document_merge_is_accepted(self) -> None:
        report = self.root / "report.md"
        report.write_text("one\ntwo\nthree\nfour\n", encoding="utf-8")
        common = self.commit(self.state)
        report.write_text("base\ntwo\nthree\nfour\n", encoding="utf-8")
        left = self.commit(self.state)
        self.checkout(common)
        report.write_text("one\ntwo\nthree\nhead\n", encoding="utf-8")
        right = self.commit(self.state)
        report.write_text("base\ntwo\nthree\nhead\n", encoding="utf-8")
        result = self.commit(self.state)
        candidate = self.candidate(left, right, result)
        observed = self.verify(left, right, candidate)
        self.assertEqual(observed.returncode, 0, observed.stderr)

    def test_candidate_runs_check_and_outcome_and_preserves_source_closure(self) -> None:
        # Fixture focuses on CI orchestration. The real workflow commands own outcome semantics.
        engine = self.repo / "skills/ai-dev-workflow/scripts"
        (engine / "aidw/records").mkdir(parents=True)
        (engine / "aidw/records/parsers.py").write_text(
            "def parse_report(repo, task):\n"
            "    return {'status': (repo / '.ai-dev-workflow/tasks' / task / 'report.md').read_text().strip()}\n",
            encoding="utf-8")
        (engine / "workflow.py").write_text(
            "import json, sys\nfrom pathlib import Path\n"
            "repo = Path(sys.argv[sys.argv.index('--repo') + 1]) if '--repo' in sys.argv else Path.cwd()\n"
            "if sys.argv[1] == 'check':\n"
            "    print(json.dumps({'ok': not (repo / 'invalid').exists()}))\n"
            "else:\n"
            "    print(json.dumps({'allowed': ['Partially Completed' if (repo / 'feature').exists() "
            "else 'Completed']}))\n", encoding="utf-8")
        common = self.commit(self.state)
        (self.repo / "feature").write_text("parallel product change", encoding="utf-8")
        left = self.commit(self.state)
        self.checkout(common)
        closed = {**self.state, "status": "closed", "stage": "FINAL_REPORT", "outcome": "Completed"}
        (self.root / "report.md").write_text("Completed\n", encoding="utf-8")
        right = self.commit(closed)
        (self.repo / "feature").write_text("parallel product change", encoding="utf-8")
        combined = self.commit(closed)
        candidate = self.candidate(left, right, combined)
        args = [sys.executable, str(TOOL), "--base", left, "--head", right, "--candidate", candidate]
        result = subprocess.run(args, cwd=self.repo, text=True, capture_output=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("historical closure verified", result.stdout)
        self.assertEqual(self.git("status", "--porcelain"), "")
        (self.repo / "invalid").touch()
        result = subprocess.run(args, cwd=self.repo, text=True, capture_output=True)
        self.assertEqual(result.returncode, 1)
        self.assertIn("checkout is dirty", result.stderr)
        self.checkout(right)
        (self.repo / "invalid").touch()
        invalid = self.commit(closed)
        candidate = self.candidate(left, invalid, invalid)
        args = [sys.executable, str(TOOL), "--base", left, "--head", invalid, "--candidate", candidate]
        result = subprocess.run(args, cwd=self.repo, text=True, capture_output=True)
        self.assertEqual(result.returncode, 1)
        self.assertIn("inconsistent records", result.stderr)
        self.checkout(right)
        (self.root / "report.md").write_text("Partially Completed\n", encoding="utf-8")
        mismatch = self.commit(closed)
        candidate = self.candidate(left, mismatch, mismatch)
        args = [sys.executable, str(TOOL), "--base", left, "--head", mismatch, "--candidate", candidate]
        result = subprocess.run(args, cwd=self.repo, text=True, capture_output=True)
        self.assertEqual(result.returncode, 1)
        self.assertIn("report status disagrees", result.stderr)
