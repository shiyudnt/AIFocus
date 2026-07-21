from __future__ import annotations

import base64
import ctypes
import sys
from ctypes import wintypes
from pathlib import Path


CRYPTPROTECT_UI_FORBIDDEN = 0x1


class DATA_BLOB(ctypes.Structure):
    _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_byte))]


def _blob(data: bytes) -> tuple[DATA_BLOB, ctypes.Array]:
    buffer = ctypes.create_string_buffer(data)
    blob = DATA_BLOB(len(data), ctypes.cast(buffer, ctypes.POINTER(ctypes.c_byte)))
    return blob, buffer


class CredentialStore:
    """Encrypt secrets with Windows DPAPI, scoped to the current user."""

    def __init__(self, path: Path) -> None:
        self.path = path

    def save_api_key(self, api_key: str) -> None:
        key = api_key.strip()
        if not key:
            raise ValueError("API 密钥不能为空")
        encrypted = self._protect(key.encode("utf-8"))
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_bytes(base64.b64encode(encrypted))

    def load_api_key(self) -> str:
        if not self.path.exists():
            return ""
        try:
            encrypted = base64.b64decode(self.path.read_bytes(), validate=True)
            return self._unprotect(encrypted).decode("utf-8")
        except (OSError, ValueError, UnicodeDecodeError):
            return ""

    @staticmethod
    def _protect(data: bytes) -> bytes:
        if sys.platform != "win32":
            raise RuntimeError("密钥加密目前只支持 Windows")
        source, source_buffer = _blob(data)
        target = DATA_BLOB()
        crypt32 = ctypes.windll.crypt32
        kernel32 = ctypes.windll.kernel32
        if not crypt32.CryptProtectData(
            ctypes.byref(source),
            "AI Focus Assistant",
            None,
            None,
            None,
            CRYPTPROTECT_UI_FORBIDDEN,
            ctypes.byref(target),
        ):
            raise ctypes.WinError()
        try:
            return ctypes.string_at(target.pbData, target.cbData)
        finally:
            kernel32.LocalFree(target.pbData)

    @staticmethod
    def _unprotect(data: bytes) -> bytes:
        if sys.platform != "win32":
            raise RuntimeError("密钥解密目前只支持 Windows")
        source, source_buffer = _blob(data)
        target = DATA_BLOB()
        crypt32 = ctypes.windll.crypt32
        kernel32 = ctypes.windll.kernel32
        if not crypt32.CryptUnprotectData(
            ctypes.byref(source),
            None,
            None,
            None,
            None,
            CRYPTPROTECT_UI_FORBIDDEN,
            ctypes.byref(target),
        ):
            raise ctypes.WinError()
        try:
            return ctypes.string_at(target.pbData, target.cbData)
        finally:
            kernel32.LocalFree(target.pbData)
