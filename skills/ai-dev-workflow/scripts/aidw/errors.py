"""The engine's single error type."""
from __future__ import annotations

from typing import Optional


class WorkflowError(Exception):
    """A refused gate or invalid input, reported to the agent; exit code 1 unless set."""

    def __init__(self, message: str, code: int = 1, action: Optional[str] = None) -> None:
        super().__init__(message)
        self.code = code
        self.action = action  # optional safe next step for the CLI to show before the reason (presentation only)


class ReviewChanged(WorkflowError):
    """The reviewed context could not be revalidated before any approval write."""


class BaselineRefused(WorkflowError):
    """Spec approval refused because the requirement baseline is not approved and current; shown verbatim."""


class DecisionsRefused(WorkflowError):
    """Plan approval refused because a cited decision is not approved and current; shown verbatim."""
