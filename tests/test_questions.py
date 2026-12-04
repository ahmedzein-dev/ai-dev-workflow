import json
from unittest.mock import patch
from helpers import WorkflowTestCase
from aidw.core import questions
from aidw.errors import WorkflowError
from aidw.store.engineering import EngineeringStore


class QuestionsTest(WorkflowTestCase):
    def test_dispositions_and_stale_revision(self):
        raw = self.wf("questions", "ask", "behavior", "Which behavior changes?", "--type", "requirement",
                      "--why", "Scope", "--impact", "high", "--needed-by", "SPEC_APPROVAL")
        first = json.loads(raw)
        ledger = EngineeringStore(self.repo)
        with self.assertRaisesRegex(WorkflowError, "source line"):
            questions.dispose(ledger, first["id"], first["revision"], "derive", "Behavior", "missing.py:1")
        current = first
        for action, source in (("answer", "Owner response"), ("derive", "app.py:1"),
                               ("assume", "Current UI confirmed"), ("defer", "Decision is downstream")):
            current = questions.dispose(ledger, first["id"], current["revision"], action, action, source)
            self.assertEqual(questions.DISPOSITIONS[action], current["fields"]["status"])
        with self.assertRaisesRegex(WorkflowError, "revision changed"):
            questions.dispose(ledger, first["id"], first["revision"], "answer", "Old decision", "Old response")

    def test_view_recovery_does_not_replay_saved_record(self):
        ledger = EngineeringStore(self.repo)
        old = ledger.create("Q", {"key": "legacy", "text": "Legacy question"})
        self.assertIsNone(questions.list_questions(ledger)[0]["fields"]["status"])
        with patch.object(ledger, "_write_question_view", side_effect=OSError("write failed")):
            with self.assertRaisesRegex(WorkflowError, "Q-2 was saved"):
                questions.ask(ledger, "scope", "What changes?", "requirement", "Impact", "medium", "SPEC_APPROVAL")
        ledger.rebuild_question_view()
        self.assertEqual([old["id"], "Q-2"], [row["id"] for row in questions.list_questions(ledger)])
        self.assertIn("Q-2", (self.repo / ".ai-dev-workflow/engineering/questions.md").read_text(encoding="utf-8"))
