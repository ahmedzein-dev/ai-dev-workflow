"""OS-backed trust provenance checks, independent of checkout and environment."""
from __future__ import annotations

from contextlib import ExitStack, contextmanager
import ctypes
from ctypes import wintypes
import errno
import os
from pathlib import Path
import stat
import sys
from typing import Any, Iterator

from aidw.errors import WorkflowError

TRUST_REFUSAL = "Approval trust is unavailable or unsafe. Ask the trust administrator to provision the protected registry."
WINDOWS_TRUST_KEY = ("SOFTWARE", "AIDevWorkflow", "ApprovalTrust")
WINDOWS_TRUST_VALUE = "Manifest"
_ADMIN_SIDS = {
    "S-1-5-18",  # Local System
    "S-1-5-32-544",  # Built-in Administrators
    "S-1-5-80-956008885-3418522649-1831038044-1853292631-2271478464",  # TrustedInstaller
}
# These Windows pseudo-SIDs convey owner rights or become concrete trustees when inherited.
# Every opened object's actual owner and effective descendant ACL are checked first.
_OWNER_TRUSTEES = {"S-1-3-0", "S-1-3-4"}  # CREATOR OWNER, OWNER RIGHTS
_FILE_WRITE = 0x500D0156  # GENERIC_WRITE/ALL, ACL/owner/delete, write data/attributes and delete child.
_REGISTRY_WRITE = 0x500D0026  # GENERIC_WRITE/ALL, WRITE_DAC/OWNER, DELETE, SET_VALUE, CREATE_SUB_KEY/LINK.


def _darwin_protected(fd: int) -> bool:
    """The Darwin mode bits alone do not constrain an extended ACL."""
    lib = ctypes.CDLL("libSystem.B.dylib", use_errno=True)
    lib.acl_get_fd_np.argtypes = [ctypes.c_int, ctypes.c_int]
    lib.acl_get_fd_np.restype = ctypes.c_void_p
    lib.acl_free.argtypes = [ctypes.c_void_p]
    lib.acl_get_entry.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.POINTER(ctypes.c_void_p)]
    lib.acl_get_tag_type.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_int)]
    acl = lib.acl_get_fd_np(fd, 0x100)  # ACL_TYPE_EXTENDED
    if not acl:
        return ctypes.get_errno() == errno.ENOENT
    try:
        entry = ctypes.c_void_p()
        selector = 0  # ACL_FIRST_ENTRY
        while True:
            ctypes.set_errno(0)
            result = lib.acl_get_entry(acl, selector, ctypes.byref(entry))
            if result != 0:
                # Darwin returns -1/EINVAL when there is no further entry.
                return result == -1 and ctypes.get_errno() == errno.EINVAL
            tag = ctypes.c_int()
            if lib.acl_get_tag_type(entry, ctypes.byref(tag)) != 0 or tag.value != 2:  # ACL_EXTENDED_DENY
                return False
            selector = -1  # ACL_NEXT_ENTRY
    finally:
        lib.acl_free(acl)


def _posix_permissions(fd: int, directory: bool, owners: tuple[int, ...]) -> None:
    info = os.fstat(fd)
    expected_type = stat.S_ISDIR if directory else stat.S_ISREG
    if not expected_type(info.st_mode) or info.st_uid not in owners or info.st_mode & 0o022:
        raise WorkflowError(TRUST_REFUSAL)
    if sys.platform == "darwin" and not _darwin_protected(fd):
        raise WorkflowError(TRUST_REFUSAL)


@contextmanager
def protected_posix_file(path: Path, owners: tuple[int, ...] = (0,)) -> Iterator[int]:
    """Open the fixed path without following links, checking each traversed directory."""
    if not path.is_absolute() or ".." in path.parts or not hasattr(os, "O_NOFOLLOW"):
        raise WorkflowError(TRUST_REFUSAL)
    flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
    with ExitStack() as stack:
        parent = os.open(path.anchor, flags | os.O_DIRECTORY)
        stack.callback(os.close, parent)
        _posix_permissions(parent, True, owners)
        for part in path.parts[1:-1]:
            parent = os.open(part, flags | os.O_DIRECTORY, dir_fd=parent)
            stack.callback(os.close, parent)
            _posix_permissions(parent, True, owners)
        fd = os.open(path.name, flags, dir_fd=parent)
        stack.callback(os.close, fd)
        _posix_permissions(fd, False, owners)
        yield fd


def _windows_library(name: str) -> Any:
    return getattr(ctypes, "WinDLL")(name, winmode=0x800)  # LOAD_LIBRARY_SEARCH_SYSTEM32


def _function(library: Any, name: str, result: Any, *arguments: Any) -> Any:
    function = getattr(library, name)
    function.argtypes = list(arguments)
    function.restype = result
    return function


def _sid_string(advapi: Any, kernel: Any, sid: ctypes.c_void_p) -> str:
    valid_sid = _function(advapi, "IsValidSid", wintypes.BOOL, ctypes.c_void_p)
    convert = _function(advapi, "ConvertSidToStringSidW", wintypes.BOOL,
                        ctypes.c_void_p, ctypes.POINTER(ctypes.c_wchar_p))
    free = _function(kernel, "LocalFree", ctypes.c_void_p, ctypes.c_void_p)
    value = ctypes.c_wchar_p()
    if not sid or not valid_sid(sid) or not convert(sid, ctypes.byref(value)):
        raise WorkflowError(TRUST_REFUSAL)
    try:
        return value.value or ""
    finally:
        free(ctypes.cast(value, ctypes.c_void_p))


def _ace_is_safe(ace_type: int, flags: int, mask: int, sid: str, owners: set[str], mutation: int) -> bool:
    # Denies cannot authorize modification. Unknown allow/callback/object formats are refused.
    return (ace_type == 1 or (ace_type == 0
            and (bool(flags & 0x08) or not mask & mutation or sid in owners or sid in _OWNER_TRUSTEES)))


def _check_windows_security(advapi: Any, kernel: Any, handle: ctypes.c_void_p, *,
                            object_type: int, owners: set[str], mutation: int) -> None:
    ptr = ctypes.c_void_p
    out = ctypes.POINTER(ptr)
    security = _function(advapi, "GetSecurityInfo", wintypes.DWORD, ptr, ctypes.c_int,
                         wintypes.DWORD, out, out, out, out, out)
    free = _function(kernel, "LocalFree", ptr, ptr)
    valid_acl = _function(advapi, "IsValidAcl", wintypes.BOOL, ptr)
    get_ace = _function(advapi, "GetAce", wintypes.BOOL, ptr, wintypes.DWORD, out)
    owner, dacl, descriptor = ptr(), ptr(), ptr()
    result = security(handle, object_type, 5, ctypes.byref(owner), None, ctypes.byref(dacl), None,
                      ctypes.byref(descriptor))  # OWNER | DACL
    try:
        if result or not dacl or not valid_acl(dacl) or _sid_string(advapi, kernel, owner) not in owners:
            raise WorkflowError(TRUST_REFUSAL)
        assert dacl.value is not None
        count = ctypes.c_ushort.from_address(dacl.value + 4).value  # ACL.AceCount
        for index in range(count):
            ace = ptr()
            if not get_ace(dacl, index, ctypes.byref(ace)) or ace.value is None:
                raise WorkflowError(TRUST_REFUSAL)
            kind, flags = ctypes.string_at(ace, 2)
            if kind == 1:  # ACCESS_DENIED_ACE
                continue
            size = ctypes.c_ushort.from_address(ace.value + 2).value
            if kind != 0 or size < 16:
                raise WorkflowError(TRUST_REFUSAL)
            mask = ctypes.c_uint32.from_address(ace.value + 4).value
            sid = _sid_string(advapi, kernel, ptr(ace.value + 8))
            if not _ace_is_safe(kind, flags, mask, sid, owners, mutation):
                raise WorkflowError(TRUST_REFUSAL)
    finally:
        if descriptor:
            free(descriptor)


def read_windows_trust(limit: int) -> bytes:
    """Open the fixed HKLM 64-bit view with no user-controlled location."""
    return _read_windows_registry(WINDOWS_TRUST_KEY, limit)


def _read_windows_registry(parts: tuple[str, ...], limit: int) -> bytes:
    """Refuse registry links and untrusted owners or ACL grants on every ancestor."""
    import winreg

    advapi, kernel = _windows_library("advapi32"), _windows_library("kernel32")
    ptr, dword = ctypes.c_void_p, wintypes.DWORD
    open_key = _function(advapi, "RegOpenKeyExW", wintypes.LONG, ptr, ctypes.c_wchar_p,
                         dword, dword, ctypes.POINTER(ptr))
    close_key = _function(advapi, "RegCloseKey", wintypes.LONG, ptr)
    query = _function(advapi, "RegQueryValueExW", wintypes.LONG, ptr, ctypes.c_wchar_p, ptr,
                      ctypes.POINTER(dword), ptr, ctypes.POINTER(dword))
    access = getattr(winreg, "KEY_READ") | getattr(winreg, "KEY_WOW64_64KEY")
    root = ptr(ctypes.c_int32(getattr(winreg, "HKEY_LOCAL_MACHINE")).value)
    with ExitStack() as stack:
        for name in parts:
            handle = ptr()
            if open_key(root, name, 8, access, ctypes.byref(handle)) != 0:  # REG_OPTION_OPEN_LINK
                raise WorkflowError(TRUST_REFUSAL)
            stack.callback(close_key, handle)
            link_type, link_size = dword(), dword()
            # A real link has a SymbolicLinkValue. Only a missing marker is accepted.
            if query(handle, "SymbolicLinkValue", None, ctypes.byref(link_type), None, ctypes.byref(link_size)) != 2:
                raise WorkflowError(TRUST_REFUSAL)
            _check_windows_security(advapi, kernel, handle, object_type=4, owners=_ADMIN_SIDS,
                                    mutation=_REGISTRY_WRITE)
            root = handle
        size, value_type = dword(limit), dword()
        data = ctypes.create_string_buffer(limit)
        if (query(root, WINDOWS_TRUST_VALUE, None, ctypes.byref(value_type), data, ctypes.byref(size))
                or value_type.value != getattr(winreg, "REG_BINARY") or not 0 < size.value <= limit):
            raise WorkflowError(TRUST_REFUSAL)
        _check_windows_security(advapi, kernel, root, object_type=4, owners=_ADMIN_SIDS, mutation=_REGISTRY_WRITE)
        return data.raw[:size.value]


def windows_system_directory() -> Path:
    kernel = _windows_library("kernel32")
    lookup = _function(kernel, "GetSystemDirectoryW", wintypes.UINT, ctypes.c_wchar_p, wintypes.UINT)
    path = ctypes.create_unicode_buffer(32768)
    count = lookup(path, len(path))
    if not 0 < count < len(path):
        raise WorkflowError(TRUST_REFUSAL)
    return Path(path.value)


def _windows_current_sid(advapi: Any, kernel: Any) -> str:
    ptr = ctypes.c_void_p
    current_process = _function(kernel, "GetCurrentProcess", ptr)
    open_token = _function(advapi, "OpenProcessToken", wintypes.BOOL, ptr, wintypes.DWORD, ctypes.POINTER(ptr))
    token_info = _function(advapi, "GetTokenInformation", wintypes.BOOL, ptr, ctypes.c_int, ptr,
                           wintypes.DWORD, ctypes.POINTER(wintypes.DWORD))
    close_handle = _function(kernel, "CloseHandle", wintypes.BOOL, ptr)
    handle = ptr()
    if not open_token(current_process(), 8, ctypes.byref(handle)):  # TOKEN_QUERY
        raise WorkflowError(TRUST_REFUSAL)
    try:
        user, length = ctypes.create_string_buffer(2048), wintypes.DWORD()
        if not token_info(handle, 1, user, len(user), ctypes.byref(length)):  # TokenUser
            raise WorkflowError(TRUST_REFUSAL)
        return _sid_string(advapi, kernel, ptr.from_buffer(user))
    finally:
        close_handle(handle)


def protected_windows_path(path: Path, *, directory: bool, account: bool, private: bool = False) -> None:
    """Check opened NTFS paths for reparse points and rights that let untrusted users replace the input."""
    if not path.is_absolute() or len(path.drive) != 2 or path.drive[1] != ":" or ".." in path.parts:
        raise WorkflowError(TRUST_REFUSAL)
    advapi, kernel = _windows_library("advapi32"), _windows_library("kernel32")
    owners = _ADMIN_SIDS | {_windows_current_sid(advapi, kernel)} if account else _ADMIN_SIDS
    ptr, dword = ctypes.c_void_p, wintypes.DWORD
    open_file = _function(kernel, "CreateFileW", ptr, ctypes.c_wchar_p, dword, dword, ptr, dword, dword, ptr)
    close = _function(kernel, "CloseHandle", wintypes.BOOL, ptr)
    info = _function(kernel, "GetFileInformationByHandleEx", wintypes.BOOL, ptr, ctypes.c_int, ptr, dword)
    paths = [*reversed(path.parents), path]
    with ExitStack() as stack:
        for current in paths:
            final = current == path
            expect_directory = not final or directory
            # Read control and attributes. OPEN_REPARSE_POINT and BACKUP_SEMANTICS also open directories.
            handle = open_file(str(current), 0x20080, 3, None, 3, 0x02200000, None)
            if handle in (None, ptr(-1).value):
                raise WorkflowError(TRUST_REFUSAL)
            stack.callback(close, handle)
            attributes = (dword * 2)()
            if (not info(handle, 9, attributes, ctypes.sizeof(attributes)) or attributes[0] & 0x400
                    or bool(attributes[0] & 0x10) != expect_directory):
                raise WorkflowError(TRUST_REFUSAL)
            mutation = _FILE_WRITE
            if not final and current != path.parent:
                # Outer ancestors may permit new, independent children. The immediate parent cannot,
                # since an executable can load a neighboring dependency.
                mutation &= ~0x6
            if final and private:
                mutation |= 0x80000001  # GENERIC_READ or FILE_READ_DATA/LIST_DIRECTORY
            _check_windows_security(advapi, kernel, handle, object_type=1, owners=owners, mutation=mutation)
