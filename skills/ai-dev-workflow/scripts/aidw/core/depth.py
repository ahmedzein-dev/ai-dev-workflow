"""Evidence-based recommendations on the single L0–L3 scale."""
from __future__ import annotations

import hashlib
import json
from typing import Any

from aidw.errors import WorkflowError
from aidw.infra.secrets import assert_no_secrets

LEVELS = ("L0", "L1", "L2", "L3")
SIGNALS = {
    "localized": ("L0", "Localized, reversible correction with no contract change"),
    "bounded": ("L1", "Bounded behavior change"),
    "contract": ("L2", "Significant contract change"),
    "data": ("L2", "Persisted data change"),
    "components": ("L2", "Cross-component change"),
    "critical": ("L3", "High-consequence or broad change"),
    "irreversible": ("L3", "Difficult-to-reverse change"),
    "unknown": ("L1", "Material impact or risk is unknown"),
}
MAX_OBSERVATIONS = 16


def _text(value: Any) -> bool:
    return (isinstance(value, str) and 0 < len(value) <= 240 and value == value.strip()
            and all(c.isprintable() for c in value))


def valid_metadata(value: Any) -> bool:
    if not isinstance(value, dict) or set(value) - {"observations", "resolved", "reason"}:
        return False
    observations = value.get("observations")
    if not isinstance(observations, list) or len(observations) > MAX_OBSERVATIONS:
        return False
    if not all(isinstance(row, dict) and set(row) == {"signal", "evidence"}
               and isinstance(row["signal"], str) and row["signal"] in SIGNALS
               and _text(row["evidence"]) for row in observations):
        return False
    return ("resolved" not in value and "reason" not in value
            or value.get("resolved") in LEVELS and _text(value.get("reason")))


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


def checked_text(value: Any, field: str) -> str:
    if not _text(value):
        raise WorkflowError(f"{field} must contain 1–240 printable characters.")
    assert_no_secrets(value, field)
    return str(value)
