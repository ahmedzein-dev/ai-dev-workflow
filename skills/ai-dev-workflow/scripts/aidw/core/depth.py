"""Evidence-based recommendations on the single L0–L3 scale."""
from __future__ import annotations

import hashlib
import json
from typing import Any

from aidw.errors import WorkflowError
from aidw.records.depth import SIGNALS

EXPERIENCES = {"L0": "Quick", "L1": "Standard", "L2": "Standard", "L3": "Deep"}
EXPERIENCE_OPTIONS = ("quick", "standard", "deep")


def resolve_experience(experience: str, recommended: str, minimum: str | None) -> str:
    """Resolve a requested label on the existing depth scale."""
    if experience == "quick":
        return "L0"
    if experience == "deep":
        return "L3"
    if experience != "standard":
        raise WorkflowError("Choose Quick, Standard or Deep.")
    if minimum == "L3":
        raise WorkflowError("Standard is unavailable because the mandatory minimum is L3. Choose Deep (L3).")
    return min("L2", max("L1", recommended, minimum or "L0"))



def status(state: dict[str, Any]) -> dict[str, Any]:
    depth = state.get("depth", {})
    observations = depth.get("observations", [])
    known = [row for row in observations if row["signal"] != "unknown"]
    choice = max((SIGNALS[row["signal"]][0] for row in known), default="L1")
    uncertain = [row["evidence"] for row in observations if row["signal"] == "unknown"]
    if uncertain:
        uncertain.append("Verify the listed unknowns in project evidence or ask the decision owner.")
    if not known:
        uncertain.append("Record an observed impact and risk signal before relying on a recommendation.")
    if choice != "L0" and any(row["signal"] == "localized" for row in known):
        uncertain.append("Localized and deeper signals coexist. Check which evidence describes the whole change.")
    if uncertain:
        choice = max(choice, "L1")
    leading = min((row for row in known if SIGNALS[row["signal"]][0] == choice),
                  key=lambda row: (row["signal"], row["evidence"]), default=None)
    rationale = SIGNALS[leading["signal"]][1] if leading else "Provisional depth while impact is unresolved."
    revision = hashlib.sha256(json.dumps(state, ensure_ascii=True, sort_keys=True).encode()).hexdigest()
    return {"recommended": choice, "rationale": rationale,
            "leading_evidence": leading["evidence"] if leading else None,
            "observations": observations, "uncertainty": uncertain, "resolved": depth.get("resolved"),
            "resolution_reason": depth.get("reason"), "revision": revision}
