"""Lazy Windows DPAPI adapter for app-owned pairing records.

Importing this module is safe on non-Windows systems. The Windows bindings are
loaded only when a DPAPI operation is requested.
"""

class SecureStorageError(Exception):
    """DPAPI is unavailable or rejected a protected record."""


def _bindings():
    try:
        import pywintypes
        import win32crypt
    except ImportError as exc:
        raise SecureStorageError("Windows DPAPI bindings are unavailable") from exc
    return pywintypes, win32crypt


def protect(data, description, entropy):
    """Protect bytes for the current Windows user, never the local machine."""
    pywintypes, win32crypt = _bindings()
    try:
        return win32crypt.CryptProtectData(data, description, entropy, None, None, 1)
    except pywintypes.error as exc:
        raise SecureStorageError("Windows DPAPI could not protect the record") from exc


def unprotect(data, entropy):
    """Unprotect bytes and return the DPAPI description and payload."""
    pywintypes, win32crypt = _bindings()
    try:
        return win32crypt.CryptUnprotectData(data, entropy, None, None, 1)
    except pywintypes.error as exc:
        raise SecureStorageError("Windows DPAPI could not unprotect the record") from exc
