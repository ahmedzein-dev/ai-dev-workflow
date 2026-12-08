"""The opt-in `enumerated-conditions` detector, tested on the real FlutterOps release-gate requirement (FR-50)."""
from __future__ import annotations

import unittest
from pathlib import Path

from helpers import WorkflowTestCase  # noqa: F401  (puts the engine on sys.path)
from aidw.core.spec import judgment_flags
from aidw.records.markdown import Doc

FIXTURE = Path(__file__).parent / "fixtures" / "spec" / "flutterops_fr48_fr51.md"


def rules(**detector: object) -> dict:
    return {"judgment": [{"id": "J5", "rule": "Enumerated conditions are itemized",
                          "detectors": [{"type": "enumerated-conditions", **detector}]}]}


def flags(text: str, **detector: object) -> list:
    return judgment_flags(Doc(text), rules(**detector), {})


class EnumeratedConditionsTest(unittest.TestCase):
    def test_flutterops_fr50_is_flagged_with_its_nine_conditions_and_nothing_else_is(self) -> None:
        found = flags(FIXTURE.read_text(encoding="utf-8"))
        self.assertEqual(["J5:FR-50:enumerated"], [f["id"] for f in found])
        self.assertIn("FR-50 enumerates 9 conditions", found[0]["message"])
        self.assertIn("individually identifiable", found[0]["message"])
        self.assertTrue(found[0]["dismissable"])

    def test_inline_numbering_is_flagged_from_three_conditions(self) -> None:
        three = "- **FR-1:** Release needs: 1) tests pass; 2) the audit is clean; 3) the owner approves.\n"
        two = "- **FR-1:** Release needs: 1) tests pass; 2) the audit is clean.\n"
        parenthesized = "- **FR-1:** Needs (1) a, (2) b and (3) c.\n"
        self.assertEqual(1, len(flags(three)))
        self.assertEqual([], flags(two))
        self.assertEqual(1, len(flags(parenthesized)))
        self.assertEqual([], flags(two, min=2)[1:])
        self.assertEqual(1, len(flags(two, min=2)))

    def test_numbers_inside_a_condition_and_version_tags_are_not_markers(self) -> None:
        text = ("- **FR-1:** Gate rows 16, 17 and 20 (v4) pass.\n  items 2, 3 and 4 (see section 5) are listed.\n"
                "  Prices went from 1.5 to 3.5.\n")
        self.assertEqual([], flags(text))

    def test_numbering_must_start_at_one_and_continue(self) -> None:
        self.assertEqual([], flags("- **FR-1:** Steps:\n  2. b\n  3. c\n  4. d\n"))
        self.assertEqual([], flags("- **FR-1:** Steps:\n  1. a\n  3. c\n  4. d\n"))

    def test_another_prefix_and_absence_of_the_detector(self) -> None:
        text = "- **REQ-1:** Needs:\n  1. a\n  2. b\n  3. c\n"
        self.assertEqual([], flags(text))
        self.assertEqual(1, len(flags(text, of="REQ")))
        self.assertEqual([], judgment_flags(Doc(text), {"judgment": []}, {}))

    def test_a_continuation_stops_at_the_next_block(self) -> None:
        text = "- **FR-1:** Needs:\n  1. a\n  2. b\n- **FR-2:** Then:\n  3. c\n"
        self.assertEqual([], flags(text))


if __name__ == "__main__":
    unittest.main()
