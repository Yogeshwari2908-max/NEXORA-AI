from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy.orm import Session

from app.api.deps import bearer_scheme, get_current_user
from app.core.config import get_settings
from app.core.rate_limit import enforce_auth_rate_limit
from app.core.security import (
    create_access_token,
    decode_token,
    generate_reset_token,
    hash_password,
    hash_token,
    verify_password,
)
from app.database.session import get_db
from app.models.user import RevokedToken, User
from app.schemas.auth import (
    AuthTokenResponse,
    PasswordResetConfirmRequest,
    PasswordResetRequest,
    PasswordResetResponse,
    UserLoginRequest,
    UserProfileUpdateRequest,
    UserRegisterRequest,
    UserResponse,
)
from app.services.activity_service import log_activity

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


@router.post("/register", response_model=AuthTokenResponse, status_code=status.HTTP_201_CREATED)
def register(
    payload: UserRegisterRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    enforce_auth_rate_limit(request)
    normalized_email = payload.email.lower().strip()
    existing = db.query(User).filter(User.email == normalized_email).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    user = User(
        name=payload.name.strip(),
        email=normalized_email,
        password_hash=hash_password(payload.password),
        preferences={"theme": "dark"},
    )
    db.add(user)
    db.flush()
    log_activity(db, user.id, "user_registered", "user", user.id, {"email": user.email})
    db.commit()
    db.refresh(user)

    settings = get_settings()
    token = create_access_token(user.id)
    return AuthTokenResponse(
        access_token=token,
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        user=UserResponse.model_validate(user),
    )


@router.post("/login", response_model=AuthTokenResponse)
def login(
    payload: UserLoginRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    enforce_auth_rate_limit(request)
    normalized_email = payload.email.lower().strip()
    user = db.query(User).filter(User.email == normalized_email).first()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    log_activity(db, user.id, "user_login", "user", user.id)
    db.commit()

    settings = get_settings()
    token = create_access_token(user.id)
    return AuthTokenResponse(
        access_token=token,
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        user=UserResponse.model_validate(user),
    )


@router.post("/logout")
def logout(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if credentials and credentials.credentials:
        try:
            payload = decode_token(credentials.credentials)
            jti = payload.get("jti")
            exp = payload.get("exp")
            if jti:
                exists = db.query(RevokedToken).filter(RevokedToken.jti == jti).first()
                if not exists:
                    exp_dt = datetime.fromtimestamp(exp, tz=timezone.utc) if exp else None
                    db.add(RevokedToken(jti=jti, expires_at=exp_dt))
        except Exception:
            pass

    log_activity(db, current_user.id, "user_logout", "user", current_user.id)
    db.commit()
    return {"message": "Logged out successfully."}


@router.get("/me", response_model=UserResponse)
def get_me(current_user: User = Depends(get_current_user)):
    return UserResponse.model_validate(current_user)


@router.put("/me", response_model=UserResponse)
def update_me(
    payload: UserProfileUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if payload.name is not None:
        current_user.name = payload.name.strip()
    if payload.bio is not None:
        current_user.bio = payload.bio.strip()
    if payload.preferences is not None:
        merged = dict(current_user.preferences or {})
        merged.update(payload.preferences)
        current_user.preferences = merged

    db.commit()
    db.refresh(current_user)
    return UserResponse.model_validate(current_user)


@router.post("/password-reset/request", response_model=PasswordResetResponse)
def request_password_reset(
    payload: PasswordResetRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    enforce_auth_rate_limit(request)
    settings = get_settings()
    user = db.query(User).filter(User.email == payload.email.lower().strip()).first()
    if not user:
        return PasswordResetResponse(
            message="If an account exists for this email, a password reset token has been generated."
        )

    raw_token, hashed = generate_reset_token()
    user.reset_token_hash = hashed
    user.reset_token_expires_at = datetime.now(timezone.utc) + timedelta(minutes=30)
    db.commit()

    # In non-production dev/test mode, return preview token to simplify local testing without SMTP
    preview = raw_token if settings.APP_ENV in {"development", "test"} else None
    return PasswordResetResponse(
        message="If an account exists for this email, a password reset token has been generated.",
        reset_token_preview=preview,
    )


@router.post("/password-reset/confirm")
def confirm_password_reset(
    payload: PasswordResetConfirmRequest,
    db: Session = Depends(get_db),
):
    token_hash = hash_token(payload.token)
    user = db.query(User).filter(User.reset_token_hash == token_hash).first()
    now = datetime.now(timezone.utc)
    if not user or not user.reset_token_expires_at:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid or expired reset token.")

    exp = user.reset_token_expires_at
    if exp.tzinfo is None:
        exp = exp.replace(tzinfo=timezone.utc)
    if exp < now:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Reset token has expired.")

    user.password_hash = hash_password(payload.new_password)
    user.reset_token_hash = None
    user.reset_token_expires_at = None
    log_activity(db, user.id, "password_reset", "user", user.id)
    db.commit()
    return {"message": "Password has been reset successfully."}
