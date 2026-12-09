"""The engine's single error type."""
from __future__ import annotations


class WorkflowError(Exception):
    """A refused gate or invalid input, reported to the agent; exit code 1 unless set."""

    def __init__(self, message: str, code: int = 1) -> None:
        super().__init__(message)
        self.code = code


class ReviewChanged(WorkflowError):
    """The reviewed context could not be revalidated before any approval write."""


class BaselineRefused(WorkflowError):
    """Spec approval refused because the requirement baseline is not approved and current; shown verbatim."""
