from __future__ import annotations

from backend.utils.encryption import decrypt_value, encrypt_value


def encrypt(value: str) -> str:
    return encrypt_value(value)


def decrypt(value: str) -> str:
    return decrypt_value(value)
