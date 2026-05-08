import os
from cryptography.fernet import Fernet


def _get_cipher() -> Fernet:
    key = os.environ.get("ONS_ENCRYPTION_KEY")
    if not key:
        raise ValueError("ONS_ENCRYPTION_KEY not set")
    return Fernet(key)


def encrypt_value(value: str) -> str:
    """Encrypt a plaintext string using the configured Fernet key."""
    cipher = _get_cipher()
    return cipher.encrypt(value.encode()).decode()


def decrypt_value(encrypted_value: str) -> str:
    """Decrypt a Fernet-encrypted string back to plaintext."""
    cipher = _get_cipher()
    return cipher.decrypt(encrypted_value.encode()).decode()
