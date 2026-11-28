import hashlib
import os
import secrets
from datetime import datetime, timedelta, timezone
from uuid import uuid4

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from jose import JWTError, jwt

ph = PasswordHasher()

JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY", "dev-access-secret-key-change-in-production-32chars")
JWT_REFRESH_SECRET_KEY = os.getenv("JWT_REFRESH_SECRET_KEY", "dev-refresh-secret-key-change-in-production-32chars")
JWT_ALGORITHM = "HS256"
ACCESS_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "60"))
REFRESH_EXPIRE_DAYS = int(os.getenv("REFRESH_TOKEN_EXPIRE_DAYS", "7"))


def hash_password(raw: str) -> str:
    return ph.hash(raw)


def verify_password(raw: str, hashed: str) -> bool:
    try:
        return ph.verify(hashed, raw)
    except VerifyMismatchError:
        return False


def create_access_token(user_id: str, role: str, email: str, full_name: str) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": user_id,
        "role": role,
        "email": email,
        "full_name": full_name,
        "type": "access",
        "jti": str(uuid4()),
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=ACCESS_EXPIRE_MINUTES)).timestamp()),
    }
    return jwt.encode(payload, JWT_SECRET_KEY, algorithm=JWT_ALGORITHM)


def create_refresh_token(user_id: str) -> tuple[str, str, datetime]:
    now = datetime.now(timezone.utc)
    exp = now + timedelta(days=REFRESH_EXPIRE_DAYS)
    jti = str(uuid4())
    token = jwt.encode(
        {"sub": user_id, "type": "refresh", "jti": jti, "iat": int(now.timestamp()), "exp": int(exp.timestamp())},
        JWT_REFRESH_SECRET_KEY,
        algorithm=JWT_ALGORITHM,
    )
    return token, jti, exp


def decode_refresh_token(token: str) -> dict:
    payload = jwt.decode(token, JWT_REFRESH_SECRET_KEY, algorithms=[JWT_ALGORITHM])
    if payload.get("type") != "refresh":
        raise JWTError("Invalid token type")
    return payload


def generate_secure_token(n: int = 24) -> str:
    return secrets.token_urlsafe(n)


def hash_token(raw: str) -> str:
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()
