from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
import os
from typing import Optional
from uuid import UUID

from fastapi import Depends, FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from jose import JWTError
from pydantic import BaseModel, ConfigDict, EmailStr, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db, init_and_seed_db
from app.models import AuthActionToken, RefreshToken, TokenPurpose, User, UserRole
from app.security import (
    create_access_token,
    create_refresh_token,
    decode_refresh_token,
    generate_secure_token,
    hash_password,
    hash_token,
    verify_password,
)
from shared.auth import TokenUser, get_current_user, require_roles
from shared.messaging import EventBus
from shared.responses import BadRequestError, ConflictError, NotFoundError, UnauthorizedError, ok, register_exception_handlers

event_bus = EventBus()


class RegisterReq(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=150)
    email: EmailStr
    phone_number: Optional[str] = None
    password: str = Field(..., min_length=6)
    role: UserRole = UserRole.CUSTOMER


class LoginReq(BaseModel):
    email: EmailStr
    password: str


class RefreshReq(BaseModel):
    refresh_token: str


class UserUpdateReq(BaseModel):
    full_name: Optional[str] = None
    phone_number: Optional[str] = None


class ChangePwdReq(BaseModel):
    current_password: str
    new_password: str = Field(..., min_length=6)


class ForgotPwdReq(BaseModel):
    email: EmailStr


class ResetPwdReq(BaseModel):
    token: str
    new_password: str = Field(..., min_length=6)


class VerifyEmailReq(BaseModel):
    token: str


class AdminStatusReq(BaseModel):
    is_active: Optional[bool] = None
    is_verified: Optional[bool] = None
    role: Optional[UserRole] = None


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    full_name: str
    email: str
    phone_number: Optional[str] = None
    role: UserRole
    is_active: bool
    is_verified: bool
    created_at: datetime
    updated_at: datetime


async def _issue_pair(db: AsyncSession, user: User) -> tuple[str, str]:
    access = create_access_token(str(user.id), user.role.value, user.email, user.full_name)
    refresh, jti, exp = create_refresh_token(str(user.id))
    db.add(RefreshToken(user_id=user.id, jti=jti, token_hash=hash_token(refresh), expires_at=exp))
    return access, refresh


@asynccontextmanager
async def lifespan(_: FastAPI):
    await init_and_seed_db()
    await event_bus.connect()
    yield
    await event_bus.close()


def create_app() -> FastAPI:
    app = FastAPI(title="Auth Microservice", version="1.0.0", lifespan=lifespan)
    origins = [o.strip() for o in os.getenv("CORS_ORIGINS", "http://localhost:3000").split(",") if o.strip()]
    app.add_middleware(CORSMiddleware, allow_origins=origins, allow_credentials=True, allow_methods=["*"], allow_headers=["*"])
    register_exception_handlers(app)

    @app.get("/health")
    async def health():
        return ok({"service": "auth-service", "status": "ok"})

    @app.post("/api/v1/auth/register", status_code=status.HTTP_201_CREATED)
    async def register(payload: RegisterReq, request: Request, db: AsyncSession = Depends(get_db)):
        if await db.scalar(select(User).where(User.email == payload.email.lower())):
            raise ConflictError("An account with this email already exists.")
        role = payload.role if payload.role in (UserRole.CUSTOMER, UserRole.ORGANIZER) else UserRole.CUSTOMER
        user = User(
            full_name=payload.full_name.strip(),
            email=payload.email.lower().strip(),
            phone_number=payload.phone_number,
            password_hash=hash_password(payload.password),
            role=role,
            is_active=True,
            is_verified=False,
        )
        db.add(user)
        await db.flush()
        raw_verify = generate_secure_token(24)
        db.add(AuthActionToken(user_id=user.id, purpose=TokenPurpose.EMAIL_VERIFICATION, token_hash=hash_token(raw_verify), expires_at=datetime.now(timezone.utc) + timedelta(hours=24)))
        access, refresh = await _issue_pair(db, user)
        await db.commit()
        await db.refresh(user)

        await event_bus.publish("user.registered", {
            "user_id": str(user.id),
            "email": user.email,
            "full_name": user.full_name,
            "verify_token": raw_verify,
        })
        await event_bus.publish("audit.event", {
            "actor_id": str(user.id),
            "action": "user.register",
            "resource_type": "user",
            "resource_id": str(user.id),
            "ip_address": request.client.host if request.client else None,
        })
        return ok({
            "user": UserOut.model_validate(user).model_dump(mode="json"),
            "access_token": access,
            "refresh_token": refresh,
            "token_type": "bearer",
            "verification_token_dev": raw_verify,
        }, "Account registered successfully")

    @app.post("/api/v1/auth/login")
    async def login(payload: LoginReq, request: Request, db: AsyncSession = Depends(get_db)):
        user = await db.scalar(select(User).where(User.email == payload.email.lower().strip(), User.deleted_at.is_(None)))
        if not user or not verify_password(payload.password, user.password_hash):
            raise UnauthorizedError("Invalid email or password.")
        if not user.is_active:
            raise UnauthorizedError("Your account has been disabled.")
        access, refresh = await _issue_pair(db, user)
        await db.commit()
        await event_bus.publish("audit.event", {
            "actor_id": str(user.id), "action": "user.login", "resource_type": "user", "resource_id": str(user.id),
            "ip_address": request.client.host if request.client else None,
        })
        return ok({
            "user": UserOut.model_validate(user).model_dump(mode="json"),
            "access_token": access,
            "refresh_token": refresh,
            "token_type": "bearer",
        }, "Logged in successfully")

    @app.post("/api/v1/auth/refresh")
    async def refresh(payload: RefreshReq, db: AsyncSession = Depends(get_db)):
        try:
            decoded = decode_refresh_token(payload.refresh_token)
            uid = UUID(decoded["sub"])
            jti = decoded["jti"]
        except (JWTError, KeyError, ValueError):
            raise UnauthorizedError("Invalid or expired refresh token.")

        stored = await db.scalar(select(RefreshToken).where(RefreshToken.jti == jti, RefreshToken.user_id == uid, RefreshToken.revoked_at.is_(None)))
        now = datetime.now(timezone.utc)
        if not stored or stored.token_hash != hash_token(payload.refresh_token):
            raise UnauthorizedError("Refresh token revoked.")
        exp = stored.expires_at if stored.expires_at.tzinfo else stored.expires_at.replace(tzinfo=timezone.utc)
        if exp < now:
            raise UnauthorizedError("Refresh token expired.")
        user = await db.get(User, uid)
        if not user or not user.is_active:
            raise UnauthorizedError("User inactive.")
        stored.revoked_at = now
        access, new_refresh = await _issue_pair(db, user)
        await db.commit()
        return ok({
            "user": UserOut.model_validate(user).model_dump(mode="json"),
            "access_token": access,
            "refresh_token": new_refresh,
            "token_type": "bearer",
        }, "Tokens refreshed")

    @app.post("/api/v1/auth/logout")
    async def logout(payload: RefreshReq | None = None, db: AsyncSession = Depends(get_db)):
        if payload and payload.refresh_token:
            try:
                jti = decode_refresh_token(payload.refresh_token).get("jti")
                stored = await db.scalar(select(RefreshToken).where(RefreshToken.jti == jti))
                if stored and not stored.revoked_at:
                    stored.revoked_at = datetime.now(timezone.utc)
                    await db.commit()
            except Exception:
                pass
        return ok({}, "Logged out successfully")

    @app.get("/api/v1/auth/me")
    async def get_me(token_user: TokenUser = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
        user = await db.get(User, token_user.id)
        if not user:
            raise NotFoundError("User not found.")
        return ok(UserOut.model_validate(user).model_dump(mode="json"))

    @app.patch("/api/v1/auth/me")
    async def update_me(payload: UserUpdateReq, token_user: TokenUser = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
        user = await db.get(User, token_user.id)
        if not user:
            raise NotFoundError("User not found.")
        if payload.full_name is not None:
            user.full_name = payload.full_name.strip()
        if payload.phone_number is not None:
            user.phone_number = payload.phone_number.strip()
        await db.commit()
        await db.refresh(user)
        return ok(UserOut.model_validate(user).model_dump(mode="json"), "Profile updated")

    @app.post("/api/v1/auth/change-password")
    async def change_password(payload: ChangePwdReq, token_user: TokenUser = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
        user = await db.get(User, token_user.id)
        if not user or not verify_password(payload.current_password, user.password_hash):
            raise BadRequestError("Current password is incorrect.")
        user.password_hash = hash_password(payload.new_password)
        await db.commit()
        return ok({}, "Password changed successfully")

    @app.post("/api/v1/auth/forgot-password")
    async def forgot_password(payload: ForgotPwdReq, db: AsyncSession = Depends(get_db)):
        user = await db.scalar(select(User).where(User.email == payload.email.lower().strip()))
        raw_token = None
        if user:
            raw_token = generate_secure_token(24)
            db.add(AuthActionToken(user_id=user.id, purpose=TokenPurpose.PASSWORD_RESET, token_hash=hash_token(raw_token), expires_at=datetime.now(timezone.utc) + timedelta(hours=1)))
            await db.commit()
            await event_bus.publish("user.password_reset_requested", {"email": user.email, "reset_token": raw_token})
        return ok({"reset_token_dev": raw_token}, "If an account exists, a reset link has been sent.")

    @app.post("/api/v1/auth/reset-password")
    async def reset_password(payload: ResetPwdReq, db: AsyncSession = Depends(get_db)):
        rec = await db.scalar(select(AuthActionToken).where(AuthActionToken.token_hash == hash_token(payload.token), AuthActionToken.purpose == TokenPurpose.PASSWORD_RESET, AuthActionToken.used_at.is_(None)))
        if not rec:
            raise BadRequestError("Invalid or used token.")
        user = await db.get(User, rec.user_id)
        if not user:
            raise NotFoundError("User not found.")
        user.password_hash = hash_password(payload.new_password)
        rec.used_at = datetime.now(timezone.utc)
        await db.commit()
        return ok({}, "Password reset successfully")

    @app.post("/api/v1/auth/verify-email")
    async def verify_email(payload: VerifyEmailReq, db: AsyncSession = Depends(get_db)):
        rec = await db.scalar(select(AuthActionToken).where(AuthActionToken.token_hash == hash_token(payload.token), AuthActionToken.purpose == TokenPurpose.EMAIL_VERIFICATION, AuthActionToken.used_at.is_(None)))
        if not rec:
            raise BadRequestError("Invalid token.")
        user = await db.get(User, rec.user_id)
        if user:
            user.is_verified = True
            rec.used_at = datetime.now(timezone.utc)
            await db.commit()
        return ok({}, "Email verified")

    # Admin user management endpoints
    @app.get("/api/v1/admin/users")
    async def admin_list_users(role: UserRole | None = None, _: TokenUser = Depends(require_roles("admin")), db: AsyncSession = Depends(get_db)):
        stmt = select(User).where(User.deleted_at.is_(None))
        if role:
            stmt = stmt.where(User.role == role)
        users = (await db.scalars(stmt.order_by(User.created_at.desc()))).all()
        return ok([UserOut.model_validate(u).model_dump(mode="json") for u in users])

    @app.patch("/api/v1/admin/users/{user_id}/status")
    async def admin_update_user(user_id: UUID, payload: AdminStatusReq, admin: TokenUser = Depends(require_roles("admin")), db: AsyncSession = Depends(get_db)):
        user = await db.get(User, user_id)
        if not user:
            raise NotFoundError("User not found.")
        if payload.is_active is not None:
            user.is_active = payload.is_active
        if payload.is_verified is not None:
            user.is_verified = payload.is_verified
        if payload.role is not None:
            user.role = payload.role
        await db.commit()
        await db.refresh(user)
        await event_bus.publish("audit.event", {
            "actor_id": str(admin.id), "action": "admin.user.status_update", "resource_type": "user", "resource_id": str(user.id),
            "details": payload.model_dump(exclude_none=True, mode="json"),
        })
        return ok(UserOut.model_validate(user).model_dump(mode="json"), "User status updated")

    @app.get("/internal/stats")
    async def internal_stats(db: AsyncSession = Depends(get_db)):
        total_users = await db.scalar(select(func.count()).where(User.deleted_at.is_(None))) or 0
        total_organizers = await db.scalar(select(func.count()).where(User.role == UserRole.ORGANIZER, User.deleted_at.is_(None))) or 0
        return {"total_users": total_users, "total_organizers": total_organizers}

    return app


app = create_app()
