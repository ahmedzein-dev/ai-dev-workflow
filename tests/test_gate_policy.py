"""Compare transition and refusal behavior with the verified pre-refactor engine."""
from __future__ import annotations

import hashlib
import json
import unittest
from pathlib import Path
from unittest.mock import patch

import helpers  # noqa: F401
from aidw.constants import STAGES, TASK_TYPES
from aidw.core import gates
from aidw.errors import WorkflowError
from aidw.store.state import validate_state_data

BASELINE = "8e087b353717d5be3eb813e7c2bab23a1bb94566573810d8acf8ffe2faa22284"


def transcript_digest() -> str:
    repo = Path("synthetic")
    observations = []
    # Exercise stage routing independently of check inputs, then pin actual predicate order below.
    real = gates.forward_problems
    with patch.object(gates, "forward_problems", return_value=[]) as entry:
        for task_type in TASK_TYPES:
            for current in STAGES:
                for target in [*STAGES, "UNKNOWN"]:
                    for reason in (None, "Owner requested early report"):
                        state = {"id": "example", "type": task_type, "stage": current,
                                 "status": "active", "history": []}
                        entry.reset_mock()
                        try:
                            gates.transition(repo, state, {}, target, reason, "codex")
                            event = state["history"][-1]
                            effect = [event["from"], event["to"], event.get("reason")]
                        except WorkflowError as exc:
                            effect = [str(exc)]
                        observations.append([current, target, reason, effect, state["stage"], entry.called])

    state = {"id": "example", "stage": "IMPLEMENTATION", "progress": {}, "approvals": {}}
    with patch.multiple(
        gates, parse_dependencies=lambda *_: {"classified": False, "problems": ["bad dependency"]},
        spec_check=lambda *_: {"mandatory": [{"rule": "R1", "message": "missing"}],
                               "flags": [{"message": "flagged"}], "judgment": {"J1": {"status": "pending"}}},
        approval_status=lambda *_args: (False, f"{_args[-1]} approval changed"),
        plan_check=lambda *_: {"mandatory": [{"rule": "P1", "message": "missing"}]},
        plan_steps=lambda *_: ["S1", "S2"], code_fingerprint=lambda *_: "fingerprint",
        # This transcript pins the historical routing and predicates. Revision behavior
        # has its own end-to-end coverage with actual approved records.
        current_steps=lambda *_: {}, _revision_gate_problems=lambda *_: [],
        check_freshness=lambda *_: [({"id": "lint", "required": True}, None, "stale"),
                                    ({"id": "unit"}, {"status": "failed"}, "fresh")],
        parse_matrix=lambda *_: ({"AC-2": {"status": "Failed"}}, ["bad row"]),
        expected_items=lambda *_: ["AC-1", "AC-2"],
        parse_audit=lambda *_: {"problems": ["invalid finding"], "open": ["F-1"]},
    ):
        for target in STAGES:
            observations.append([target, real(repo, state, {}, target)])
    return hashlib.sha256(json.dumps(observations, ensure_ascii=True).encode("utf-8")).hexdigest()


class GatePolicyTest(unittest.TestCase):
    def test_baseline_transition_transcript(self) -> None:
        self.assertEqual(transcript_digest(), BASELINE)

    def test_existing_types_and_stage_validation(self) -> None:
        for task_type in TASK_TYPES:
            state = {"schema": 1, "id": "example", "type": task_type,
                     "stage": "DISCOVERY", "status": "active", "history": [], "approvals": {}}
            validate_state_data(state, "example", Path("state.json"))
            self.assertNotIn("mode", state)
            state["mode"] = "future"
            with self.assertRaisesRegex(WorkflowError, "unknown workflow mode"):
                validate_state_data(state, "example", Path("state.json"))
            before = dict(state)
            with self.assertRaisesRegex(WorkflowError, "Unknown workflow mode"):
                gates.transition(Path("."), state, {}, "FINAL_REPORT", "reason", "codex")
            self.assertEqual(before, state)
