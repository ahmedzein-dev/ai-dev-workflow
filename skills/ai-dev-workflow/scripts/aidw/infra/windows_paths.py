"""Native validation for optional log files. Imported only on the Windows log path."""
from __future__ import annotations

import contextlib
import ctypes
from ctypes import wintypes
from pathlib import Path
from typing import Any, Iterator

_PTR = ctypes.c_void_p
_DWORD = wintypes.DWORD
class UnsafeLogAccess(Exception):
    """A path-free reason the optional log cannot be published."""


def _library(name: str) -> Any:
    return getattr(ctypes, "WinDLL")(name, winmode=0x800, use_last_error=True)


def _call(library: Any, name: str, result: Any, *arguments: Any) -> Any:
    fn = getattr(library, name)
    fn.argtypes = list(arguments)
    fn.restype = result
    return fn


@contextlib.contextmanager
def hold_directory(path: Path) -> Iterator[None]:
    """Prevent replacement of an ancestor while a protected child is in use."""
    kernel = _library("kernel32")
    open_file = _call(kernel, "CreateFileW", _PTR, ctypes.c_wchar_p, _DWORD, _DWORD, _PTR, _DWORD, _DWORD, _PTR)
    close = _call(kernel, "CloseHandle", wintypes.BOOL, _PTR)
    handle = open_file(str(path), 0x80, 3, None, 3, 0x02200000, None)
    if handle in (None, _PTR(-1).value):
        raise UnsafeLogAccess("the Windows directory could not be held safely")
    try:
        info = _call(kernel, "GetFileInformationByHandleEx", wintypes.BOOL, _PTR, ctypes.c_int, _PTR, _DWORD)
        attr = (_DWORD * 2)()
        if not info(handle, 9, attr, ctypes.sizeof(attr)) or attr[0] & 0x410 != 0x10:
            raise UnsafeLogAccess("the Windows directory is not an ordinary directory")
        yield
    finally:
        close(handle)
