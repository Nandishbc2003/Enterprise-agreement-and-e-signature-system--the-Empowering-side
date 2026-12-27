"""Password hashing, token hashing, and JWT helpers."""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import re
import secrets
import time

from backend.domain import ServiceError

try:
    from argon2 import PasswordHasher
    from argon2.exceptions import VerifyMismatchError
    _hasher = PasswordHasher(time_cost=3, memory_cost=65536, parallelism=2)
except Exception:  # pragma: no cover - argon2-cffi is in requirements
    _hasher = None
    VerifyMismatchError = Exception


def validate_password(password: str) -> None:
    if len(password or "") < 10:
        raise ServiceError("Password must be at least 10 characters", 422, "weak_password")
    if not re.search(r"[A-Z]", password) or not re.search(r"[a-z]", password):
        raise ServiceError("Password must contain upper and lower case letters", 422, "weak_password")
    if not re.search(r"\d", password):
        raise ServiceError("Password must contain a number", 422, "weak_password")
    if not re.search(r"[^A-Za-z0-9]", password):
        raise ServiceError("Password must contain a symbol", 422, "weak_password")


def hash_password(password: str) -> str:
    validate_password(password)
    if _hasher is not None:
        return _hasher.hash(password)
    salt = os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 310000)
    return "pbkdf2$" + base64.b64encode(salt).decode() + "$" + base64.b64encode(digest).decode()


def verify_password(password: str, stored: str) -> bool:
    if not stored:
        return False
    if stored.startswith("$argon2"):
        if _hasher is None:
            return False
        try:
            return _hasher.verify(stored, password)
        except Exception:
            return False
    if stored.startswith("pbkdf2$"):
        try:
            _, salt_b64, digest_b64 = stored.split("$", 2)
            digest = hashlib.pbkdf2_hmac("sha256", password.encode(), base64.b64decode(salt_b64), 310000)
            return hmac.compare_digest(base64.b64encode(digest).decode(), digest_b64)
        except Exception:
            return False
    return False


def new_token() -> str:
    return secrets.token_urlsafe(32)


def hash_token(token: str) -> str:
    return hashlib.sha256((token or "").encode()).hexdigest()


def _b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def _b64url_decode(data: str) -> bytes:
    return base64.urlsafe_b64decode(data + "=" * (-len(data) % 4))


def create_jwt(payload: dict, secret: str, expire_minutes: int = 15) -> str:
    body = dict(payload)
    now = int(time.time())
    body.update({"iat": now, "exp": now + expire_minutes * 60})
    try:
        import jwt as pyjwt
        return pyjwt.encode(body, secret, algorithm="HS256")
    except Exception:
        header = _b64url(json.dumps({"alg": "HS256", "typ": "JWT"}, separators=(",", ":")).encode())
        claims = _b64url(json.dumps(body, separators=(",", ":")).encode())
        signing_input = f"{header}.{claims}".encode()
        signature = _b64url(hmac.new(secret.encode(), signing_input, hashlib.sha256).digest())
        return f"{header}.{claims}.{signature}"


def decode_jwt(token: str, secret: str) -> dict:
    try:
        import jwt as pyjwt
        return pyjwt.decode(token, secret, algorithms=["HS256"])
    except ImportError:
        pass
    except Exception as exc:
        raise ValueError("Invalid or expired token") from exc
    try:
        header, claims, signature = token.split(".")
        expected = _b64url(hmac.new(secret.encode(), f"{header}.{claims}".encode(), hashlib.sha256).digest())
        if not hmac.compare_digest(signature, expected):
            raise ValueError("Invalid token signature")
        payload = json.loads(_b64url_decode(claims))
        if int(payload.get("exp", 0)) < int(time.time()):
            raise ValueError("Token expired")
        return payload
    except ValueError:
        raise
    except Exception as exc:
        raise ValueError("Invalid token") from exc
