"""Per-invocation memoization for read-only evaluations (F2.5.3 FR-14).

A read-only command or hook enters `read_only_evaluation()`; inside it `memoized` returns a value computed once for a
namespace and key. Nothing outlives the `with` block and nothing is shared between invocations or threads. Every
write boundary calls `invalidate()`: from then on, in that invocation, nothing is served from memory, so a mutating
or confirming operation never receives a memoized value. Outside a read-only evaluation `memoized` just computes."""
from __future__ import annotations

import contextlib
import contextvars
from typing import Any, Callable, Dict, Hashable, Iterator, Optional

_OFF = "__invalidated__"
_CONTEXT: contextvars.ContextVar[Optional[Dict[Any, Any]]] = contextvars.ContextVar("aidw_read_only", default=None)


@contextlib.contextmanager
def read_only_evaluation() -> Iterator[None]:
    if _CONTEXT.get() is not None:  # a nested read-only call shares the outer evaluation
        yield
        return
    token = _CONTEXT.set({})
    try:
        yield
    finally:
        _CONTEXT.reset(token)


def active() -> bool:
    """True while a read-only evaluation is open and has not been invalidated by a write."""
    store = _CONTEXT.get()
    return store is not None and _OFF not in store


def memoized(namespace: str, key: Hashable, compute: Callable[[], Any]) -> Any:
    """The value for (namespace, key), computed once per read-only evaluation. A raised exception is not cached."""
    store = _CONTEXT.get()
    if store is None or _OFF in store:
        return compute()
    slot = (namespace, key)
    if slot not in store:
        store[slot] = compute()
    return store[slot]


def invalidate() -> None:
    """A write boundary: nothing is memoized from here on in this invocation."""
    store = _CONTEXT.get()
    if store is not None:
        store.clear()
        store[_OFF] = True
