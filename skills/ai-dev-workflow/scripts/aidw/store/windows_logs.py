"""Native validation for optional log files. Imported only on the Windows log path."""
from __future__ import annotations

import contextlib
import ctypes
from ctypes import wintypes
from pathlib import Path
from typing import Any, Iterator
from aidw.infra.windows_paths import UnsafeLogAccess, hold_directory as hold_directory, _library, _call

_PTR = ctypes.c_void_p
_DWORD = wintypes.DWORD
_SYSTEM = "S-1-5-18"
_ADMINISTRATORS = "S-1-5-32-544"
_OWNER_TRUSTEES = {"S-1-3-0", "S-1-3-4"}  # Creator Owner and Owner Rights




def _sid(advapi: Any, kernel: Any, address: Any) -> str:
    valid = _call(advapi, "IsValidSid", wintypes.BOOL, _PTR)
    convert = _call(advapi, "ConvertSidToStringSidW", wintypes.BOOL, _PTR, ctypes.POINTER(ctypes.c_wchar_p))
    free = _call(kernel, "LocalFree", _PTR, _PTR)
    result = ctypes.c_wchar_p()
    if not address or not valid(address) or not convert(address, ctypes.byref(result)):
        raise UnsafeLogAccess("a Windows log trustee could not be resolved")
    try:
        if not result.value:
            raise UnsafeLogAccess("a Windows log trustee could not be resolved")
        return result.value
    finally:
        free(ctypes.cast(result, _PTR))


def _current_user(advapi: Any, kernel: Any) -> str:
    process = _call(kernel, "GetCurrentProcess", _PTR)
    open_token = _call(advapi, "OpenProcessToken", wintypes.BOOL, _PTR, _DWORD, ctypes.POINTER(_PTR))
    token_info = _call(advapi, "GetTokenInformation", wintypes.BOOL, _PTR, ctypes.c_int, _PTR, _DWORD,
                       ctypes.POINTER(_DWORD))
    close = _call(kernel, "CloseHandle", wintypes.BOOL, _PTR)
    token = _PTR()
    if not open_token(process(), 8, ctypes.byref(token)):  # TOKEN_QUERY
        raise UnsafeLogAccess("the Windows account identity could not be established")
    try:
        data, size = ctypes.create_string_buffer(2048), _DWORD()
        if not token_info(token, 1, data, len(data), ctypes.byref(size)):  # TokenUser
            raise UnsafeLogAccess("the Windows account identity could not be established")
        return _sid(advapi, kernel, _PTR.from_buffer(data))
    finally:
        close(token)


def _validate_grant(kind: int, mask: int, sid: str, allowed: set[str]) -> None:
    if kind not in (0, 1):
        raise UnsafeLogAccess("the Windows log ACL contains an unsupported access entry")
    if not sid:
        raise UnsafeLogAccess("a Windows log trustee could not be resolved")
    if kind == 0 and mask and sid not in allowed and sid not in _OWNER_TRUSTEES:
        raise UnsafeLogAccess("the Windows log ACL grants access to another trustee")


def _file_rights(mask: int) -> int:
    grants = mask & 0x0FFFFFFF
    for generic, actual in ((0x80000000, 0x120089), (0x40000000, 0x120116),
                            (0x20000000, 0x1200A0), (0x10000000, 0x1F01FF)):
        if mask & generic:
            grants |= actual
    return grants


def _profile_limit(grants: dict[str, int], profile: dict[str, int]) -> None:
    for sid, rights in grants.items():
        if rights & ~profile.get(sid, 0):
            raise UnsafeLogAccess("the Windows log ACL grants rights beyond the account profile")


def _validate_handle(advapi: Any, kernel: Any, handle: Any, user: str, directory: bool) -> tuple[dict[str, int], int]:
    info = _call(kernel, "GetFileInformationByHandleEx", wintypes.BOOL, _PTR, ctypes.c_int, _PTR, _DWORD)
    attr = (_DWORD * 2)()
    if not info(handle, 9, attr, ctypes.sizeof(attr)) or attr[0] & 0x400 or bool(attr[0] & 0x10) != directory:
        raise UnsafeLogAccess("the Windows log path type or reparse status could not be established")
    out = ctypes.POINTER(_PTR)
    security = _call(advapi, "GetSecurityInfo", _DWORD, _PTR, ctypes.c_int, _DWORD, out, out, out, out, out)
    valid_acl = _call(advapi, "IsValidAcl", wintypes.BOOL, _PTR)
    get_ace = _call(advapi, "GetAce", wintypes.BOOL, _PTR, _DWORD, out)
    free = _call(kernel, "LocalFree", _PTR, _PTR)
    owner, dacl, descriptor = _PTR(), _PTR(), _PTR()
    try:
        if (security(handle, 1, 5, ctypes.byref(owner), None, ctypes.byref(dacl), None, ctypes.byref(descriptor))
                or not dacl.value or not valid_acl(dacl)):
            raise UnsafeLogAccess("the Windows log ACL could not be read")
        allowed = {user, _SYSTEM, _ADMINISTRATORS}
        owner_sid = _sid(advapi, kernel, owner)
        if owner_sid not in allowed:
            raise UnsafeLogAccess("the Windows log owner is not trusted")
        count = ctypes.c_ushort.from_address(dacl.value + 4).value
        grants: dict[str, int] = {}
        denied_rights = 0
        for index in range(count):
            entry = _PTR()
            if not get_ace(dacl, index, ctypes.byref(entry)) or not entry.value:
                raise UnsafeLogAccess("a Windows log access entry could not be read")
            kind = ctypes.c_ubyte.from_address(entry.value).value
            size = ctypes.c_ushort.from_address(entry.value + 2).value
            if kind not in (0, 1) or size < 16:
                raise UnsafeLogAccess("the Windows log ACL contains an unsupported access entry")
            mask = ctypes.c_uint32.from_address(entry.value + 4).value
            # Inheritance cannot make an outside grant safe. Check both inherited and inheritable grants.
            sid = _sid(advapi, kernel, _PTR(entry.value + 8))
            _validate_grant(kind, mask, sid, allowed)
            flags = ctypes.c_ubyte.from_address(entry.value + 1).value
            if not flags & 0x08:  # INHERIT_ONLY rights do not apply to this object
                if sid == "S-1-3-4":  # OWNER RIGHTS names the actual owner of this object
                    sid = owner_sid
                if kind == 0:
                    if sid == "S-1-3-0" and mask:
                        raise UnsafeLogAccess("an effective creator-owner trustee could not be resolved")
                    grants[sid] = grants.get(sid, 0) | _file_rights(mask)
                else:
                    denied_rights |= _file_rights(mask)
        return grants, denied_rights
    finally:
        if descriptor:
            free(descriptor)


def _identity(kernel: Any, handle: Any) -> tuple[int, int, int]:
    info = _call(kernel, "GetFileInformationByHandle", wintypes.BOOL, _PTR, _PTR)
    data = (_DWORD * 13)()
    if not info(handle, data):
        raise UnsafeLogAccess("the Windows log file identity could not be established")
    return int(data[7]), int(data[11]), int(data[12])


@contextlib.contextmanager
def protected_path(path: Path, *, directory: bool,
                   profile: dict[str, int] | None = None) -> Iterator[tuple[Any, dict[str, int]]]:
    advapi, kernel = _library("advapi32"), _library("kernel32")
    user = _current_user(advapi, kernel)
    open_file = _call(kernel, "CreateFileW", _PTR, ctypes.c_wchar_p, _DWORD, _DWORD, _PTR, _DWORD, _DWORD, _PTR)
    close = _call(kernel, "CloseHandle", wintypes.BOOL, _PTR)
    # READ_CONTROL | FILE_READ_ATTRIBUTES, and open the reparse object itself if present.
    handle = open_file(str(path), 0x20080, 3, None, 3, 0x02200000, None)
    if handle in (None, _PTR(-1).value):
        raise UnsafeLogAccess("the Windows log path could not be opened for ACL validation")
    try:
        rights, denied = _validate_handle(advapi, kernel, handle, user, directory)
        if profile is not None:
            # Upper bound on child rights: denies never justify wider allow entries, whatever their order.
            _profile_limit(rights, profile)
        # Lower bound on available profile rights: a deny could apply through a group or earlier ACE.
        yield handle, {sid: mask & ~denied for sid, mask in rights.items()}
    finally:
        close(handle)


def validate_path(path: Path, *, directory: bool) -> None:
    with protected_path(path, directory=directory):
        pass


def validate_published(path: Path, expected: tuple[int, int, int], profile: dict[str, int]) -> None:
    with protected_path(path, directory=False, profile=profile) as (handle, _):
        if _identity(_library("kernel32"), handle) != expected:
            raise UnsafeLogAccess("the Windows log file changed during publication")


def validate_file(fd: int, profile: dict[str, int]) -> tuple[int, int, int]:
    import msvcrt

    advapi, kernel = _library("advapi32"), _library("kernel32")
    handle = getattr(msvcrt, "get_osfhandle")(fd)
    rights, _ = _validate_handle(advapi, kernel, handle, _current_user(advapi, kernel), False)
    _profile_limit(rights, profile)
    return _identity(kernel, handle)


def create_directory(path: Path, profile: dict[str, int] | None = None) -> None:
    """Create the directory with an explicit protected current-user DACL."""
    class SecurityAttributes(ctypes.Structure):
        _fields_ = [("length", _DWORD), ("descriptor", _PTR), ("inherit", wintypes.BOOL)]

    advapi, kernel = _library("advapi32"), _library("kernel32")
    convert = _call(advapi, "ConvertStringSecurityDescriptorToSecurityDescriptorW", wintypes.BOOL,
                    ctypes.c_wchar_p, _DWORD, ctypes.POINTER(_PTR), _PTR)
    create = _call(kernel, "CreateDirectoryW", wintypes.BOOL, ctypes.c_wchar_p, ctypes.POINTER(SecurityAttributes))
    free = _call(kernel, "LocalFree", _PTR, _PTR)
    descriptor = _PTR()
    user = _current_user(advapi, kernel)
    mask = profile.get(user, 0) if profile is not None else 0x1F01FF  # FILE_ALL_ACCESS for this account
    if not mask or not convert(f"D:P(A;OICI;0x{mask:x};;;{user})", 1, ctypes.byref(descriptor), None):
        raise UnsafeLogAccess("a protected Windows log directory could not be created")
    try:
        attrs = SecurityAttributes(ctypes.sizeof(SecurityAttributes), descriptor, False)
        if not create(str(path), ctypes.byref(attrs)) and getattr(ctypes, "get_last_error")() != 183:  # ERROR_ALREADY_EXISTS
            raise UnsafeLogAccess("a protected Windows log directory could not be created")
    finally:
        free(descriptor)
