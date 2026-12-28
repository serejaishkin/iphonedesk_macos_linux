"""macOS Keychain-backed encryption for app-owned Wi-Fi pairing records.

The Keychain stores one random per-user wrapping key. Pairing records remain
individually authenticated encrypted blobs on disk, preserving the existing
atomic QSaveFile publication and recovery journal.
"""

import ctypes
import secrets

from cryptography.hazmat.primitives.ciphers.aead import ChaCha20Poly1305

_SERVICE = b"com.serejaishkin.iPhoneDesk.wifi-v1"
_ACCOUNT = b"record-encryption-key-v1"
_MAGIC = b"IPDW\x01"
_KEY_LENGTH = 32
_DUPLICATE_ITEM = -25299


class SecureStorageError(Exception):
    """The login Keychain is unavailable or rejected an operation."""


def _security():
    try:
        lib = ctypes.CDLL(
            "/System/Library/Frameworks/Security.framework/Security"
        )
    except OSError as exc:
        raise SecureStorageError("macOS Security framework is unavailable") from exc

    lib.SecKeychainFindGenericPassword.argtypes = [
        ctypes.c_void_p, ctypes.c_uint32, ctypes.c_char_p,
        ctypes.c_uint32, ctypes.c_char_p, ctypes.POINTER(ctypes.c_uint32),
        ctypes.POINTER(ctypes.c_void_p), ctypes.POINTER(ctypes.c_void_p),
    ]
    lib.SecKeychainFindGenericPassword.restype = ctypes.c_int32
    lib.SecKeychainAddGenericPassword.argtypes = [
        ctypes.c_void_p, ctypes.c_uint32, ctypes.c_char_p,
        ctypes.c_uint32, ctypes.c_char_p, ctypes.c_uint32,
        ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p),
    ]
    lib.SecKeychainAddGenericPassword.restype = ctypes.c_int32
    lib.SecKeychainItemFreeContent.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
    lib.SecKeychainItemFreeContent.restype = ctypes.c_int32
    return lib


def _get_key():
    lib = _security()
    length = ctypes.c_uint32()
    data = ctypes.c_void_p()
    item = ctypes.c_void_p()
    status = lib.SecKeychainFindGenericPassword(
        None, len(_SERVICE), _SERVICE, len(_ACCOUNT), _ACCOUNT,
        ctypes.byref(length), ctypes.byref(data), ctypes.byref(item),
    )
    if status == 0:
        try:
            key = ctypes.string_at(data, length.value)
        finally:
            lib.SecKeychainItemFreeContent(None, data)
        if len(key) != _KEY_LENGTH:
            raise SecureStorageError("Invalid Keychain encryption key")
        return key
    if status != -25300:  # errSecItemNotFound
        raise SecureStorageError(f"Keychain lookup failed ({status})")

    key = secrets.token_bytes(_KEY_LENGTH)
    buffer = ctypes.create_string_buffer(key)
    item = ctypes.c_void_p()
    status = lib.SecKeychainAddGenericPassword(
        None, len(_SERVICE), _SERVICE, len(_ACCOUNT), _ACCOUNT,
        len(key), ctypes.cast(buffer, ctypes.c_void_p), ctypes.byref(item),
    )
    if status == 0:
        return key
    if status == _DUPLICATE_ITEM:
        # Another process created the singleton key between lookup and insert.
        return _get_existing_key(lib)
    raise SecureStorageError(f"Keychain insert failed ({status})")


def _get_existing_key(lib):
    length = ctypes.c_uint32()
    data = ctypes.c_void_p()
    item = ctypes.c_void_p()
    status = lib.SecKeychainFindGenericPassword(
        None, len(_SERVICE), _SERVICE, len(_ACCOUNT), _ACCOUNT,
        ctypes.byref(length), ctypes.byref(data), ctypes.byref(item),
    )
    if status != 0:
        raise SecureStorageError(f"Keychain lookup failed ({status})")
    try:
        key = ctypes.string_at(data, length.value)
    finally:
        lib.SecKeychainItemFreeContent(None, data)
    if len(key) != _KEY_LENGTH:
        raise SecureStorageError("Invalid Keychain encryption key")
    return key


def _aad(description, entropy):
    if not isinstance(description, str) or not isinstance(entropy, bytes):
        raise SecureStorageError("Invalid protected-record metadata")
    return description.encode("utf-8") + b"\0" + entropy


def protect(data, description, entropy):
    """Encrypt a record with a Keychain-held key; never write plaintext."""
    if not isinstance(data, bytes):
        raise SecureStorageError("Invalid record payload")
    try:
        nonce = secrets.token_bytes(12)
        encrypted = ChaCha20Poly1305(_get_key()).encrypt(
            nonce, data, _aad(description, entropy)
        )
        return _MAGIC + nonce + encrypted
    except SecureStorageError:
        raise
    except Exception as exc:
        raise SecureStorageError("Could not encrypt the pairing record") from exc


def unprotect(data, entropy):
    """Authenticate and decrypt a record; reject unknown formats and bad tags."""
    if not isinstance(data, bytes) or len(data) < len(_MAGIC) + 12 + 16:
        raise SecureStorageError("Invalid protected-record format")
    if not data.startswith(_MAGIC):
        raise SecureStorageError("Unknown protected-record format")
    try:
        nonce = data[len(_MAGIC):len(_MAGIC) + 12]
        encrypted = data[len(_MAGIC) + 12:]
        raw = ChaCha20Poly1305(_get_key()).decrypt(
            nonce, encrypted, _aad("iPhoneDesk Wi-Fi v1", entropy)
        )
        return "iPhoneDesk Wi-Fi v1", raw
    except SecureStorageError:
        raise
    except Exception as exc:
        raise SecureStorageError("Could not authenticate the pairing record") from exc
