# User Schemas
# 用户数据验证模型
import re
from pydantic import (
    BaseModel,
    EmailStr,
    Field,
    ConfigDict,
    field_serializer,
    field_validator,
)
from datetime import datetime
from typing import Optional

from app.models.user import UserRole
from app.core.datetime_utils import serialize_utc_datetime
from app.schemas.job_category import JobCategoryId


PASSWORD_CHARACTER_PATTERNS = (
    re.compile(r"[a-z]"),
    re.compile(r"[A-Z]"),
    re.compile(r"[0-9]"),
    re.compile(r"[!@#$%^&*(),.?\":{}|<>]"),
)


def password_character_type_count(password: str) -> int:
    return sum(
        bool(pattern.search(password))
        for pattern in PASSWORD_CHARACTER_PATTERNS
    )


def validate_password_character_types(password: str) -> str:
    if password_character_type_count(password) < 2:
        raise ValueError("密码需至少包含两种字符类型")
    return password


class UserBase(BaseModel):
    """Base user schema"""

    email: EmailStr
    username: str = Field(..., min_length=3, max_length=100)
    full_name: Optional[str] = None
    role: UserRole = UserRole.CANDIDATE


class UserCreate(UserBase):
    """Schema for user registration"""

    password: str = Field(..., min_length=6, max_length=64)

    @field_validator("password")
    @classmethod
    def validate_password(cls, value: str) -> str:
        return validate_password_character_types(value)


class UserUpdate(BaseModel):
    """Schema for user update"""

    email: Optional[EmailStr] = None
    username: Optional[str] = Field(None, min_length=3, max_length=100)
    full_name: Optional[str] = None
    password: Optional[str] = Field(None, min_length=6, max_length=64)
    category: Optional[JobCategoryId] = None

    @field_validator("password")
    @classmethod
    def validate_password(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return value
        return validate_password_character_types(value)


class UserResponse(UserBase):
    """Schema for user response (excludes password)"""

    id: int
    category: Optional[JobCategoryId] = None
    is_active: bool
    is_superuser: bool
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)

    @field_serializer("created_at", "updated_at")
    def serialize_datetimes(self, value: Optional[datetime]) -> Optional[str]:
        return serialize_utc_datetime(value)


class Token(BaseModel):
    """JWT token response schema"""

    access_token: str
    token_type: str = "bearer"


class TokenData(BaseModel):
    """Token payload data"""

    user_id: Optional[int] = None
    email: Optional[str] = None


class LoginRequest(BaseModel):
    """Login request schema"""

    email: EmailStr
    password: str


class ForgotPasswordRequest(BaseModel):
    """Request a password reset link."""

    email: EmailStr


class ForgotPasswordResponse(BaseModel):
    """Password reset request response."""

    message: str
    reset_url: Optional[str] = None


class ResetPasswordRequest(BaseModel):
    """Reset password with one-time token."""

    token: str = Field(..., min_length=1)
    password: str = Field(..., min_length=6, max_length=64)
    confirm_password: str = Field(..., min_length=6, max_length=64)

    @field_validator("password")
    @classmethod
    def validate_password(cls, value: str) -> str:
        return validate_password_character_types(value)


class ChangePasswordRequest(BaseModel):
    """Change password for the current logged-in user."""

    current_password: str = Field(..., min_length=1)
    new_password: str = Field(..., min_length=6, max_length=64)
    confirm_password: str = Field(..., min_length=6, max_length=64)

    @field_validator("new_password")
    @classmethod
    def validate_password(cls, value: str) -> str:
        return validate_password_character_types(value)


class MessageResponse(BaseModel):
    """Generic message response."""

    message: str
