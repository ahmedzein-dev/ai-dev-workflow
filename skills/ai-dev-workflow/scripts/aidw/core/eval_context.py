"""One evaluation context per read-only invocation (F2.5.3 FR-14).

`status`, `outcome`, the consistency check and the hooks evaluate inside `read_only_evaluation()`: the file snapshot of
engineering records, the lock-ignore probe and approval receipt status are computed once and reused within that one
invocation only. Nothing persists between invocations. Mutating or confirming boundaries (approve and its review
confirmation, step marking, stage changes, close, recording a result, a shared run) are never run inside one, and
every state or record write calls `invalidate()` so that a write can never be followed by a memoized read."""
from __future__ import annotations

import functools
from typing import Any, Callable, TypeVar

from aidw.infra.evalmemo import active, invalidate, memoized, read_only_evaluation

__all__ = ["active", "invalidate", "memoized", "read_only", "read_only_evaluation"]

F = TypeVar("F", bound=Callable[..., Any])


def read_only(func: F) -> F:
    """Run a read-only API function inside one evaluation context."""
    @functools.wraps(func)
    def wrapped(*args: Any, **kwargs: Any) -> Any:
        with read_only_evaluation():
            return func(*args, **kwargs)
    return wrapped  # type: ignore[return-value]
