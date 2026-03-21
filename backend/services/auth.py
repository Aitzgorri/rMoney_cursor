"""
Authentication utilities: password hashing and JWT token creation / verification.
"""

from datetime import datetime, timedelta, timezone

import bcrypt
from jose import JWTError, jwt

_ALGORITHM = "HS256"
_SUBJECT = "rmoney"


def hash_password(password: str) -> str:
    """Return a bcrypt hash of *password*."""
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


def verify_password(plain: str, hashed: str) -> bool:
    """Return True if *plain* matches the stored *hashed* bcrypt hash."""
    try:
        return bcrypt.checkpw(plain.encode(), hashed.encode())
    except Exception:
        return False


def create_token(secret: str, expiry_hours: int = 24) -> str:
    """Create a signed JWT valid for *expiry_hours* hours."""
    now = datetime.now(timezone.utc)
    payload = {
        "sub": _SUBJECT,
        "iat": now,
        "exp": now + timedelta(hours=expiry_hours),
    }
    return jwt.encode(payload, secret, algorithm=_ALGORITHM)


def verify_token(token: str, secret: str) -> bool:
    """Return True if *token* is a valid, non-expired JWT signed with *secret*."""
    try:
        claims = jwt.decode(token, secret, algorithms=[_ALGORITHM])
        return claims.get("sub") == _SUBJECT
    except JWTError:
        return False
