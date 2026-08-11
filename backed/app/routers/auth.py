# Authentication Router
# 用户认证路由

from datetime import datetime, timedelta
import time
from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordRequestForm, OAuth2PasswordBearer
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.datetime_utils import utc_now_naive
from app.core.database import get_db
from app.core.security import (
    create_access_token,
    get_password_hash,
    verify_password,
    decode_access_token,
    generate_password_reset_token,
    hash_password_reset_token,
)
from app.models.user import User, UserRole
from app.models.password_reset_token import PasswordResetToken
from app.schemas.user import (
    ChangePasswordRequest,
    ForgotPasswordRequest,
    ForgotPasswordResponse,
    MessageResponse,
    ResetPasswordRequest,
    Token,
    UserCreate,
    UserResponse,
    UserUpdate,
)
from app.services.email_service import (
    is_password_reset_email_configured,
    send_password_reset_email,
)


settings = get_settings()
router = APIRouter(prefix="/auth", tags=["认证"])
RATE_LIMIT_MESSAGE = "请求过于频繁，请稍后再试"
_auth_rate_limits: dict[str, list[float]] = {}


def clear_auth_rate_limits() -> None:
    _auth_rate_limits.clear()


def _password_changed_marker(user: User) -> str | None:
    changed_at = getattr(user, "password_changed_at", None)
    if isinstance(changed_at, datetime):
        return changed_at.isoformat(timespec="microseconds")
    return None


def _rate_limit_key(request: Request, scope: str, identifier: str = "") -> str:
    client_host = request.client.host if request.client else "unknown"
    return f"{scope}:{client_host}:{identifier.lower()}"


def _enforce_auth_rate_limit(request: Request, scope: str, identifier: str = "") -> None:
    now = time.monotonic()
    cutoff = now - settings.AUTH_RATE_LIMIT_WINDOW_SECONDS
    key = _rate_limit_key(request, scope, identifier)
    attempts = [attempt for attempt in _auth_rate_limits.get(key, []) if attempt > cutoff]

    if len(attempts) >= settings.AUTH_RATE_LIMIT_MAX_ATTEMPTS:
        _auth_rate_limits[key] = attempts
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=RATE_LIMIT_MESSAGE,
        )

    attempts.append(now)
    _auth_rate_limits[key] = attempts


FORGOT_PASSWORD_MESSAGE = "如果该邮箱已注册，我们已发送密码重置邮件。"

# OAuth2 scheme for token URL
oauth2_scheme = OAuth2PasswordBearer(tokenUrl=f"{settings.API_V1_STR}/auth/login")


async def get_current_user(
    token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)
) -> User:
    """Get current user from JWT token"""
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="无效的认证凭据",
        headers={"WWW-Authenticate": "Bearer"},
    )

    payload = decode_access_token(token)
    if payload is None:
        raise credentials_exception

    user_id = payload.get("sub")
    if not isinstance(user_id, str):
        raise credentials_exception

    user = db.query(User).filter(User.id == int(user_id)).first()
    if user is None:
        raise credentials_exception

    if payload.get("pwd") != _password_changed_marker(user):
        raise credentials_exception

    return user


@router.post("/register", response_model=UserResponse)
async def register(user_in: UserCreate, db: Session = Depends(get_db)):
    """Register a new user"""
    # Check if user with this email already exists
    if db.query(User).filter(User.email == user_in.email).first():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="该邮箱已被注册"
        )

    # Check if username is taken
    if db.query(User).filter(User.username == user_in.username).first():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="该用户名已被使用"
        )

    # Create new user
    hashed_password = get_password_hash(user_in.password)

    # Handle role - convert string to enum if needed
    if isinstance(user_in.role, str):
        role = UserRole(user_in.role)
    else:
        role = user_in.role

    db_user = User(
        email=user_in.email,
        username=user_in.username,
        full_name=user_in.full_name,
        hashed_password=hashed_password,
        role=role,
        is_active=True,
        is_superuser=False,
    )

    db.add(db_user)
    db.commit()
    db.refresh(db_user)

    return db_user


@router.post("/login", response_model=Token)
async def login(
    request: Request,
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db),
):
    """Login and return JWT token"""
    _enforce_auth_rate_limit(request, "login", form_data.username)

    # Find user by email (OAuth2 form uses username field for email)
    user = db.query(User).filter(User.email == form_data.username).first()

    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="邮箱或密码错误",
            headers={"WWW-Authenticate": "Bearer"},
        )

    stored_password = str(user.hashed_password)
    if not verify_password(form_data.password, stored_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="邮箱或密码错误",
            headers={"WWW-Authenticate": "Bearer"},
        )

    is_active = bool(user.is_active)
    if not is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="用户已被禁用"
        )

    # Create access token
    access_token_expires = timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token(
        data={
            "sub": str(user.id),
            "email": user.email,
            "role": user.role.value if hasattr(user.role, "value") else user.role,
            "pwd": _password_changed_marker(user),
        },
        expires_delta=access_token_expires,
    )

    return {"access_token": access_token, "token_type": "bearer"}


@router.post(
    "/forgot-password",
    response_model=ForgotPasswordResponse,
    response_model_exclude_none=True,
)
async def forgot_password(
    payload: ForgotPasswordRequest,
    http_request: Request,
    db: Session = Depends(get_db),
):
    _enforce_auth_rate_limit(http_request, "forgot-password", str(payload.email))

    user = db.query(User).filter(User.email == payload.email).first()
    response = ForgotPasswordResponse(message=FORGOT_PASSWORD_MESSAGE)

    if user is None or not bool(getattr(user, "is_active", False)):
        return response

    now = utc_now_naive()
    (
        db.query(PasswordResetToken)
        .filter(
            PasswordResetToken.user_id == user.id,
            PasswordResetToken.used_at.is_(None),
        )
        .update({PasswordResetToken.used_at: now}, synchronize_session=False)
    )

    raw_token = generate_password_reset_token()
    token_record = PasswordResetToken(
        user_id=user.id,
        token_hash=hash_password_reset_token(raw_token),
        expires_at=now
        + timedelta(minutes=settings.PASSWORD_RESET_TOKEN_EXPIRE_MINUTES),
    )
    db.add(token_record)
    db.flush()

    origin = http_request.headers.get("origin")
    referer = http_request.headers.get("referer")
    base_url = settings.FRONTEND_URL

    if settings.DEBUG:
        base_url = origin or referer or settings.FRONTEND_URL

    base_url = base_url.rstrip("/")
    if base_url.endswith("/forgot-password"):
        base_url = base_url[: -len("/forgot-password")]

    reset_url = f"{base_url}/reset-password?token={raw_token}"

    if not settings.DEBUG or is_password_reset_email_configured():
        send_password_reset_email(
            to_email=str(user.email),
            reset_url=reset_url,
            expires_minutes=settings.PASSWORD_RESET_TOKEN_EXPIRE_MINUTES,
        )

    if settings.DEBUG:
        response.reset_url = reset_url

    return response


@router.post("/reset-password", response_model=MessageResponse)
async def reset_password(
    request: ResetPasswordRequest,
    http_request: Request,
    db: Session = Depends(get_db),
):
    _enforce_auth_rate_limit(http_request, "reset-password", request.token[:16])

    if request.password != request.confirm_password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="两次输入的密码不一致",
        )

    now = utc_now_naive()
    token_hash = hash_password_reset_token(request.token)
    token_record = (
        db.query(PasswordResetToken)
        .filter(
            PasswordResetToken.token_hash == token_hash,
            PasswordResetToken.used_at.is_(None),
        )
        .first()
    )
    expires_at = getattr(token_record, "expires_at", None)

    if token_record is None or not isinstance(expires_at, datetime) or expires_at < now:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="重置链接无效或已过期",
        )

    user = db.query(User).filter(User.id == token_record.user_id).first()
    if user is None or not bool(getattr(user, "is_active", False)):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="重置链接无效或已过期",
        )

    if verify_password(request.password, str(user.hashed_password)):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="新密码不能与当前密码相同",
        )

    setattr(user, "hashed_password", get_password_hash(request.password))
    setattr(user, "password_changed_at", now)
    setattr(token_record, "used_at", now)
    (
        db.query(PasswordResetToken)
        .filter(
            PasswordResetToken.user_id == user.id,
            PasswordResetToken.used_at.is_(None),
            PasswordResetToken.id != token_record.id,
        )
        .update({PasswordResetToken.used_at: now}, synchronize_session=False)
    )

    return MessageResponse(message="密码重置成功，请使用新密码登录。")


@router.post("/change-password", response_model=MessageResponse)
async def change_password(
    request: ChangePasswordRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if request.new_password != request.confirm_password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="??????????",
        )

    if not verify_password(request.current_password, str(current_user.hashed_password)):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="??????",
        )

    if verify_password(request.new_password, str(current_user.hashed_password)):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="????????????",
        )

    now = utc_now_naive()
    setattr(current_user, "hashed_password", get_password_hash(request.new_password))
    setattr(current_user, "password_changed_at", now)
    db.commit()

    return MessageResponse(message="?????????????")


@router.get("/me", response_model=UserResponse)
async def get_current_user_info(current_user: User = Depends(get_current_user)):
    """Get current user information"""
    return current_user


@router.patch("/me", response_model=UserResponse)
async def update_current_user(
    user_in: UserUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    update_data = user_in.model_dump(exclude_unset=True)

    if "email" in update_data:
        existing_user = (
            db.query(User)
            .filter(User.email == update_data["email"], User.id != current_user.id)
            .first()
        )
        if existing_user:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST, detail="该邮箱已被注册"
            )

    if "username" in update_data:
        existing_user = (
            db.query(User)
            .filter(
                User.username == update_data["username"], User.id != current_user.id
            )
            .first()
        )
        if existing_user:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST, detail="该用户名已被使用"
            )

    password = update_data.pop("password", None)
    if password is not None:
        setattr(current_user, "hashed_password", get_password_hash(password))
        setattr(current_user, "password_changed_at", utc_now_naive())

    for field, value in update_data.items():
        setattr(current_user, field, value)

    db.commit()
    db.refresh(current_user)

    return current_user
