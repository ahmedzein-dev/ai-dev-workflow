"""Keep the Windows inventory path pinned during directory enumeration."""
from __future__ import annotations

import ctypes
from ctypes import wintypes
from contextlib import ExitStack, contextmanager
from pathlib import Path
from typing import Iterator


@contextmanager
def pinned_directory(root: Path, folder: str) -> Iterator[Path]:
    # CreateFileW opens the reparse point itself. Holding each path component
    # with read sharing only denies concurrent write/delete handles to that directory.
    kernel = getattr(ctypes, "WinDLL")("kernel32", use_last_error=True)
    create = kernel.CreateFileW
    create.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, wintypes.LPVOID,
                       wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
    create.restype = wintypes.HANDLE
    close = kernel.CloseHandle
    close.argtypes = [wintypes.HANDLE]
    info = kernel.GetFileInformationByHandleEx
    info.argtypes = [wintypes.HANDLE, ctypes.c_int, wintypes.LPVOID, wintypes.DWORD]
    info.restype = wintypes.BOOL
    invalid = ctypes.c_void_p(-1).value
    file_list_directory, file_read_attributes = 0x01, 0x80
    share_read, open_existing = 1, 3
    backup_semantics, open_reparse_point = 0x02000000, 0x00200000
    directory, reparse_point, attribute_tag_info = 0x10, 0x400, 9
    path = root
    with ExitStack() as handles:
        for part in ("", *folder.split("/")):
            path /= part
            handle = create(str(path), file_list_directory | file_read_attributes, share_read, None, open_existing,
                            backup_semantics | open_reparse_point, None)
            if handle == invalid:
                code = getattr(ctypes, "get_last_error")()
                if code in (2, 3):
                    raise FileNotFoundError()
                raise OSError("Cannot pin profile directory.")
            handles.callback(close, handle)
            attrs = (wintypes.DWORD * 2)()
            if (not info(handle, attribute_tag_info, attrs, ctypes.sizeof(attrs))
                    or not attrs[0] & directory or attrs[0] & reparse_point):
                raise OSError("Unsafe profile directory.")
        yield path
