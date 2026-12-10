import hashlib
import secrets
from datetime import datetime, timedelta, timezone

import jwt
from jwt import PyJWTError

from app.config import settings


def create_access_token(user_id: str) -> str:
    now = datetime.now(tz=timezone.utc)
    payload = {
        "sub": user_id,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=settings.JWT_TTL_MINUTES)).timestamp()),
    }
    return jwt.encode(payload, settings.JWT_SECRET, algorithm=settings.JWT_ALG)


def _decode_token(token: str) -> dict:
    key = jwt.get_algorithm_by_name(settings.JWT_ALG).prepare_key(settings.JWT_SECRET)
    if hasattr(key, "public_key"):
        key = key.public_key()
    return jwt.decode(
        token, key, algorithms=[settings.JWT_ALG], options={"require": ["sub", "exp"]},
    )


def decode_access_token(token: str) -> str | None:
    try:
        payload = _decode_token(token)
        return payload["sub"] if "purpose" not in payload else None
    except PyJWTError:
        return None


def new_magic_token() -> tuple[str, str]:
    """Возвращает (raw, hash). raw отдаём пользователю, hash храним в БД."""
    raw = secrets.token_urlsafe(32)
    digest = hashlib.sha256(raw.encode()).hexdigest()
    return raw, digest


def hash_magic_token(raw: str) -> str:
    return hashlib.sha256(raw.encode()).hexdigest()

def create_unsubscribe_token(user_id: str) -> str:
    expires = datetime.now(tz=timezone.utc) + timedelta(days=30)
    return jwt.encode(
        {"sub": user_id, "exp": int(expires.timestamp()), "purpose": "unsubscribe"},
        settings.JWT_SECRET,
        algorithm=settings.JWT_ALG,
    )


def decode_unsubscribe_token(token: str) -> str | None:
    try:
        payload = _decode_token(token)
        return payload["sub"] if payload.get("purpose") == "unsubscribe" else None
    except PyJWTError:
        return None
