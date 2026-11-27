from datetime import datetime, timedelta, timezone
from uuid import UUID

from jose import JWTError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.exceptions import BadRequestError, ConflictError, UnauthorizedError
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_refresh_token,
    generate_secure_token,
    hash_password,
    hash_token,
    verify_password,
)
from app.models.user import AuthActionToken, RefreshToken, TokenPurpose, User, UserRole
from app.schemas.auth import LoginRequest, RegisterRequest
from app.services.email.service import email_service


async def register_user(db: AsyncSession, data: RegisterRequest) -> tuple[User, str, str, str]:
    existing = await db.scalar(select(User).where(User.email == data.email.lower()))
    if existing:
        raise ConflictError("An account with this email already exists.")

    # Self-registration allows customer or organizer (admin must be promoted by an admin or seeded)
    role = data.role if data.role in (UserRole.CUSTOMER, UserRole.ORGANIZER) else UserRole.CUSTOMER

    user = User(
        full_name=data.full_name.strip(),
        email=data.email.lower().strip(),
        phone_number=data.phone_number,
        password_hash=hash_password(data.password),
        role=role,
        is_active=True,
        is_verified=False,
    )
    db.add(user)
    await db.flush()

    raw_verify_token = generate_secure_token(24)
    db.add(
        AuthActionToken(
            user_id=user.id,
            purpose=TokenPurpose.EMAIL_VERIFICATION,
            token_hash=hash_token(raw_verify_token),
            expires_at=datetime.now(timezone.utc) + timedelta(hours=24),
        )
    )

    access_token, refresh_token = await _issue_token_pair(db, user)
    await db.commit()
    await db.refresh(user)

    verify_url = f"{settings.FRONTEND_URL}/verify-email?token={raw_verify_token}"
    await email_service.send_template(user.email, "Welcome to Ticket Booking System", "welcome.html", {"full_name": user.full_name})
    await email_service.send_template(user.email, "Verify Your Email", "email_verification.html", {"full_name": user.full_name, "verify_url": verify_url})

    return user, access_token, refresh_token, raw_verify_token


async def authenticate_user(db: AsyncSession, data: LoginRequest) -> tuple[User, str, str]:
    user = await db.scalar(
        select(User).where(User.email == data.email.lower().strip(), User.deleted_at.is_(None))
    )
    if not user or not verify_password(data.password, user.password_hash):
        raise UnauthorizedError("Invalid email or password.")
    if not user.is_active:
        raise UnauthorizedError("Your account has been deactivated. Contact support.")

    access_token, refresh_token = await _issue_token_pair(db, user)
    await db.commit()
    return user, access_token, refresh_token


async def refresh_tokens(db: AsyncSession, raw_refresh_token: str) -> tuple[User, str, str]:
    try:
        payload = decode_refresh_token(raw_refresh_token)
        user_id = UUID(payload["sub"])
        jti = payload["jti"]
    except (JWTError, KeyError, ValueError):
        raise UnauthorizedError("Invalid or expired refresh token.")

    stored = await db.scalar(
        select(RefreshToken).where(
            RefreshToken.jti == jti,
            RefreshToken.user_id == user_id,
            RefreshToken.revoked_at.is_(None),
        )
    )
    now = datetime.now(timezone.utc)
    if not stored or stored.token_hash != hash_token(raw_refresh_token):
        raise UnauthorizedError("Refresh token has been revoked or is invalid.")
    exp = stored.expires_at if stored.expires_at.tzinfo else stored.expires_at.replace(tzinfo=timezone.utc)
    if exp < now:
        raise UnauthorizedError("Refresh token expired.")

    user = await db.get(User, user_id)
    if not user or not user.is_active:
        raise UnauthorizedError("User account is not active.")

    stored.revoked_at = now
    access_token, new_refresh_token = await _issue_token_pair(db, user)
    await db.commit()
    return user, access_token, new_refresh_token


async def logout_user(db: AsyncSession, raw_refresh_token: str | None) -> None:
    if not raw_refresh_token:
        return
    try:
        payload = decode_refresh_token(raw_refresh_token)
        jti = payload.get("jti")
        if jti:
            stored = await db.scalar(select(RefreshToken).where(RefreshToken.jti == jti))
            if stored and not stored.revoked_at:
                stored.revoked_at = datetime.now(timezone.utc)
                await db.commit()
    except Exception:
        return


async def create_password_reset(db: AsyncSession, email: str) -> str | None:
    user = await db.scalar(select(User).where(User.email == email.lower().strip(), User.deleted_at.is_(None)))
    if not user:
        return None
    raw_token = generate_secure_token(24)
    db.add(
        AuthActionToken(
            user_id=user.id,
            purpose=TokenPurpose.PASSWORD_RESET,
            token_hash=hash_token(raw_token),
            expires_at=datetime.now(timezone.utc) + timedelta(hours=1),
        )
    )
    await db.commit()
    reset_url = f"{settings.FRONTEND_URL}/reset-password?token={raw_token}"
    await email_service.send_template(user.email, "Reset Your Password", "password_reset.html", {"reset_url": reset_url})
    return raw_token


async def reset_password(db: AsyncSession, raw_token: str, new_password: str) -> None:
    now = datetime.now(timezone.utc)
    record = await db.scalar(
        select(AuthActionToken).where(
            AuthActionToken.token_hash == hash_token(raw_token),
            AuthActionToken.purpose == TokenPurpose.PASSWORD_RESET,
            AuthActionToken.used_at.is_(None),
        )
    )
    if not record:
        raise BadRequestError("Invalid or already used password reset token.")
    exp = record.expires_at if record.expires_at.tzinfo else record.expires_at.replace(tzinfo=timezone.utc)
    if exp < now:
        raise BadRequestError("Password reset token has expired.")

    user = await db.get(User, record.user_id)
    if not user:
        raise BadRequestError("User not found.")

    user.password_hash = hash_password(new_password)
    record.used_at = now
    await db.commit()


async def verify_email(db: AsyncSession, raw_token: str) -> None:
    now = datetime.now(timezone.utc)
    record = await db.scalar(
        select(AuthActionToken).where(
            AuthActionToken.token_hash == hash_token(raw_token),
            AuthActionToken.purpose == TokenPurpose.EMAIL_VERIFICATION,
            AuthActionToken.used_at.is_(None),
        )
    )
    if not record:
        raise BadRequestError("Invalid verification token.")
    exp = record.expires_at if record.expires_at.tzinfo else record.expires_at.replace(tzinfo=timezone.utc)
    if exp < now:
        raise BadRequestError("Verification token expired.")

    user = await db.get(User, record.user_id)
    if user:
        user.is_verified = True
        record.used_at = now
        await db.commit()


async def _issue_token_pair(db: AsyncSession, user: User) -> tuple[str, str]:
    access_token = create_access_token(str(user.id), user.role.value)
    refresh_token, jti, expires_at = create_refresh_token(str(user.id))
    db.add(
        RefreshToken(
            user_id=user.id,
            jti=jti,
            token_hash=hash_token(refresh_token),
            expires_at=expires_at,
        )
    )
    return access_token, refresh_token
