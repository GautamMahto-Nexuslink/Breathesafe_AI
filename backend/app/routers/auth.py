from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.database import get_db
from app.models import AlertSettings, Household, PasswordResetToken, User
from app.schemas.user import (ForgotPasswordRequest, LoginRequest, RegisterRequest, ResetPasswordRequest,
                              TokenResponse, UserOut)
from app.utils.email import send_email
from app.utils.rate_limit import check as rate_check
from app.utils.security import (create_access_token, get_current_user, hash_password, hash_token, new_reset_token,
                                verify_password)

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


async def _load_user(db: AsyncSession, user_id: int) -> User:
    return (await db.execute(select(User).where(User.id == user_id).execution_options(populate_existing=True))).scalar_one()


@router.post("/register", response_model=TokenResponse, status_code=201)
async def register(body: RegisterRequest, db: AsyncSession = Depends(get_db)):
    email = body.email.lower()
    if (await db.execute(select(User).where(User.email == email))).scalar_one_or_none():
        raise HTTPException(status.HTTP_409_CONFLICT, "An account with this email already exists")
    user = User(email=email, name=body.name, hashed_password=hash_password(body.password),
                public_alias=f"{body.name.split()[0]} {body.name.split()[-1][0]}." if len(body.name.split()) > 1 else body.name)
    db.add(user)
    await db.flush()
    db.add(Household(user_id=user.id))
    db.add(AlertSettings(user_id=user.id))
    await db.commit()
    user = await _load_user(db, user.id)
    return TokenResponse(access_token=create_access_token(user.id), user=UserOut.model_validate(user))


@router.post("/login", response_model=TokenResponse)
async def login(body: LoginRequest, db: AsyncSession = Depends(get_db)):
    rate_check(f"login:{body.email.lower()}", 10, 60)
    user = (await db.execute(select(User).where(User.email == body.email.lower()))).scalar_one_or_none()
    if user is None or not verify_password(body.password, user.hashed_password):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Incorrect email or password")
    if not user.is_active:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Account disabled")
    return TokenResponse(access_token=create_access_token(user.id), user=UserOut.model_validate(user))


@router.get("/me", response_model=UserOut)
async def me(user: User = Depends(get_current_user)):
    return UserOut.model_validate(user)


@router.post("/logout")
async def logout(user: User = Depends(get_current_user)):
    # JWTs are stateless; the client discards the token. Endpoint exists for symmetry/auditing.
    return {"detail": "Logged out"}


@router.post("/forgot-password")
async def forgot_password(body: ForgotPasswordRequest, db: AsyncSession = Depends(get_db)):
    rate_check(f"forgot:{body.email.lower()}", 3, 300)
    generic = {"detail": "If an account exists for that email, a reset link has been sent."}
    user = (await db.execute(select(User).where(User.email == body.email.lower()))).scalar_one_or_none()
    if user is None:
        return generic
    raw, hashed = new_reset_token()
    db.add(PasswordResetToken(user_id=user.id, token_hash=hashed,
                              expires_at=datetime.now(timezone.utc) + timedelta(minutes=settings.password_reset_expire_minutes)))
    await db.commit()
    link = f"{settings.frontend_url.rstrip('/')}/reset-password?token={raw}"
    send_email(user.email, "Reset your BreatheSafe AI password",
               f"Hi {user.name},\n\nUse this link to reset your password (valid {settings.password_reset_expire_minutes} min):\n{link}\n")
    if settings.environment == "development":
        # Development email adapter: expose the link so the flow can be demoed without SMTP.
        return {**generic, "dev_reset_link": link}
    return generic


@router.post("/reset-password")
async def reset_password(body: ResetPasswordRequest, db: AsyncSession = Depends(get_db)):
    tok = (await db.execute(select(PasswordResetToken).where(PasswordResetToken.token_hash == hash_token(body.token))
                            )).scalar_one_or_none()
    now = datetime.now(timezone.utc)
    if tok is None or tok.used or (tok.expires_at.replace(tzinfo=tok.expires_at.tzinfo or timezone.utc) < now):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Reset link is invalid or has expired")
    user = (await db.execute(select(User).where(User.id == tok.user_id))).scalar_one()
    user.hashed_password = hash_password(body.password)
    tok.used = True
    await db.commit()
    return {"detail": "Password updated. You can now sign in."}
