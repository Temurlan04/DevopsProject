from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.exceptions import BadRequestError
from app.core.security import hash_password, verify_password
from app.db.session import get_db
from app.models.user import User
from app.schemas.auth import (
    AuthResponseData,
    ChangePasswordRequest,
    ForgotPasswordRequest,
    LoginRequest,
    RefreshRequest,
    RegisterRequest,
    ResetPasswordRequest,
    UserOut,
    UserUpdateRequest,
    VerifyEmailRequest,
)
from app.schemas.common import ok
from app.services import auth_service
from app.services.audit_service import log_audit

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/register", status_code=status.HTTP_201_CREATED)
async def register(payload: RegisterRequest, request: Request, db: AsyncSession = Depends(get_db)):
    user, access_token, refresh_token, verify_token = await auth_service.register_user(db, payload)
    await log_audit(db, "user.register", "user", str(user.id), actor_id=user.id, ip_address=request.client.host if request.client else None)
    await db.commit()
    data = AuthResponseData(user=UserOut.model_validate(user), access_token=access_token, refresh_token=refresh_token).model_dump(mode="json")
    data["verification_token_dev"] = verify_token
    return ok(data, "Account registered successfully")


@router.post("/login")
async def login(payload: LoginRequest, request: Request, db: AsyncSession = Depends(get_db)):
    user, access_token, refresh_token = await auth_service.authenticate_user(db, payload)
    await log_audit(db, "user.login", "user", str(user.id), actor_id=user.id, ip_address=request.client.host if request.client else None)
    await db.commit()
    data = AuthResponseData(user=UserOut.model_validate(user), access_token=access_token, refresh_token=refresh_token).model_dump(mode="json")
    return ok(data, "Logged in successfully")


@router.post("/refresh")
async def refresh(payload: RefreshRequest, db: AsyncSession = Depends(get_db)):
    user, access_token, refresh_token = await auth_service.refresh_tokens(db, payload.refresh_token)
    data = AuthResponseData(user=UserOut.model_validate(user), access_token=access_token, refresh_token=refresh_token).model_dump(mode="json")
    return ok(data, "Tokens refreshed successfully")


@router.post("/logout")
async def logout(payload: RefreshRequest | None = None, db: AsyncSession = Depends(get_db)):
    await auth_service.logout_user(db, payload.refresh_token if payload else None)
    return ok({}, "Logged out successfully")


@router.get("/me")
async def get_me(current_user: User = Depends(get_current_user)):
    return ok(UserOut.model_validate(current_user).model_dump(mode="json"))


@router.patch("/me")
async def update_me(
    payload: UserUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if payload.full_name is not None:
        current_user.full_name = payload.full_name.strip()
    if payload.phone_number is not None:
        current_user.phone_number = payload.phone_number.strip()
    await db.commit()
    await db.refresh(current_user)
    return ok(UserOut.model_validate(current_user).model_dump(mode="json"), "Profile updated successfully")


@router.post("/change-password")
async def change_password(
    payload: ChangePasswordRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if not verify_password(payload.current_password, current_user.password_hash):
        raise BadRequestError("Current password is incorrect.")
    current_user.password_hash = hash_password(payload.new_password)
    await db.commit()
    return ok({}, "Password changed successfully")


@router.post("/forgot-password")
async def forgot_password(payload: ForgotPasswordRequest, db: AsyncSession = Depends(get_db)):
    token = await auth_service.create_password_reset(db, payload.email)
    return ok({"reset_token_dev": token}, "If an account exists with that email, a reset link has been sent.")


@router.post("/reset-password")
async def reset_password(payload: ResetPasswordRequest, db: AsyncSession = Depends(get_db)):
    await auth_service.reset_password(db, payload.token, payload.new_password)
    return ok({}, "Password has been reset successfully")


@router.post("/verify-email")
async def verify_email(payload: VerifyEmailRequest, db: AsyncSession = Depends(get_db)):
    await auth_service.verify_email(db, payload.token)
    return ok({}, "Email verified successfully")
