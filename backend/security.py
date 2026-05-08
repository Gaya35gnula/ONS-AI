import hashlib
import os
from datetime import datetime, timedelta
from typing import Any, Dict

import bcrypt
from jose import jwt

SECRET_KEY = (os.getenv("JWT_SECRET") or os.getenv("SECRET_KEY") or "CHANGE_THIS_LATER").strip()
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60


def _normalize_password_for_bcrypt(password: str) -> str:
    encoded = password.encode("utf-8")
    if len(encoded) <= 72:
        return password
    digest = hashlib.sha256(encoded).hexdigest()
    return f"sha256${digest}"


def hash_password(password: str) -> str:
    normalized = _normalize_password_for_bcrypt(password).encode("utf-8")
    hashed = bcrypt.hashpw(normalized, bcrypt.gensalt())
    return hashed.decode("utf-8")


def verify_password(plain: str, hashed: str) -> bool:
    try:
        normalized = _normalize_password_for_bcrypt(plain).encode("utf-8")
        return bcrypt.checkpw(normalized, hashed.encode("utf-8"))
    except ValueError:
        return False


def create_access_token(data: Dict[str, Any]) -> str:
    to_encode = data.copy()
    expire_at = datetime.utcnow() + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": expire_at})
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
