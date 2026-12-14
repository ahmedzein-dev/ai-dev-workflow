"""Per-invocation memoization for read-only evaluations (F2.5.3 FR-14).

A read-only command or hook enters `read_only_evaluation()`; inside it `memoized` returns a value computed once for a
namespace and key. Nothing outlives the `with` block and nothing is shared between invocations or threads. Every
write boundary calls `invalidate()`: from then on, in that invocation, nothing is served from memory, so a mutating
or confirming operation never receives a memoized value. Outside a read-only evaluation `memoized` just computes."""
from __future__ import annotations

import contextlib
import contextvars
import sys
import threading
from typing import Any, Callable, Dict, Hashable, Iterator, Optional

_OFF = "__invalidated__"
_CONTEXT: contextvars.ContextVar[Optional[Dict[Any, Any]]] = contextvars.ContextVar("aidw_read_only", default=None)
_COMPUTING: contextvars.ContextVar[int] = contextvars.ContextVar("aidw_memo_computing", default=0)


@contextlib.contextmanager
def read_only_evaluation() -> Iterator[None]:
    if active():  # a nested read-only call shares the outer evaluation
        yield
        return
    token = _CONTEXT.set({"owner": owner()})
    try:
        yield
    finally:
        invalidate()  # expire inherited references too
        _CONTEXT.reset(token)


def owner():
    module = sys.modules.get("asyncio")
    task = None
    if module is not None:
        try:
            task = module.current_task()
        except (RuntimeError, AttributeError):
            pass
    return threading.get_ident(), task


def active() -> bool:
    """True while a read-only evaluation is open and has not been invalidated by a write."""
    store = _CONTEXT.get()
    return store is not None and store.get("owner") == owner() and _OFF not in store


def memoized(namespace: str, key: Hashable, compute: Callable[[], Any]) -> Any:
    """The value for (namespace, key), computed once per read-only evaluation. A raised exception is not cached."""
    store = _CONTEXT.get()
    if store is None or not active():
        return compute()
    slot = (namespace, key)
    if slot not in store:
        depth = _COMPUTING.set(_COMPUTING.get() + 1)
        try:
            value = compute()
        finally:
            _COMPUTING.reset(depth)
        if _OFF in store:  # the computation crossed a write boundary: serve it, keep nothing
            return value
        store[slot] = value
    return store[slot]


def computing() -> bool:
    """True while a memoized value is being computed inside a read-only evaluation. A computation is a read by
    definition; a write inside it still calls `invalidate()` itself through the write helpers."""
    return _COMPUTING.get() > 0 and _CONTEXT.get() is not None


def invalidate() -> None:
    """A write boundary: nothing is memoized from here on in this invocation."""
    store = _CONTEXT.get()
    if store is not None:
        store.clear()
        store[_OFF] = True
