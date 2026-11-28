import os
from dataclasses import dataclass
from typing import Callable, Optional
from uuid import UUID

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError, jwt

from shared.responses import ForbiddenError, UnauthorizedError

JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY", "dev-access-secret-key-change-in-production-32chars")
JWT_ALGORITHM = os.getenv("JWT_ALGORITHM", "HS256")

bearer_scheme = HTTPBearer(auto_error=False)


@dataclass
class TokenUser:
    id: UUID
    role: str
    email: str = ""
    full_name: str = ""


def decode_token(token: str) -> TokenUser:
    secret = os.getenv("JWT_SECRET_KEY", JWT_SECRET_KEY)
    try:
        payload = jwt.decode(token, secret, algorithms=[JWT_ALGORITHM])
        if payload.get("type") != "access":
            raise UnauthorizedError("Invalid access token.")
        return TokenUser(
            id=UUID(payload["sub"]),
            role=payload.get("role", "customer"),
            email=payload.get("email", ""),
            full_name=payload.get("full_name", ""),
        )
    except (JWTError, KeyError, ValueError):
        raise UnauthorizedError("Invalid or expired access token.")


async def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
) -> TokenUser:
    if not credentials or not credentials.credentials:
        raise UnauthorizedError("Missing authorization token.")
    return decode_token(credentials.credentials)


async def get_optional_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
) -> Optional[TokenUser]:
    if not credentials or not credentials.credentials:
        return None
    try:
        return decode_token(credentials.credentials)
    except Exception:
        return None


def require_roles(*allowed_roles: str) -> Callable:
    async def dependency(user: TokenUser = Depends(get_current_user)) -> TokenUser:
        if user.role not in allowed_roles:
            raise ForbiddenError("You do not have permission to perform this action.")
        return user
    return dependency
