"""Validation and vocabulary for task depth records."""
from __future__ import annotations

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
    if not isinstance(value, dict) or set(value) - {"observations", "resolved", "reason", "affected_paths", "topics"}:
        return False
    for field in ("affected_paths", "topics"):
        items = value.get(field, [])
        if not isinstance(items, list) or len(items) > 64 or not all(_text(item) for item in items):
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


def checked_text(value: Any, field: str) -> str:
    if not _text(value):
        raise WorkflowError(f"{field} must contain 1–240 printable characters.")
    assert_no_secrets(value, field)
    return str(value)
