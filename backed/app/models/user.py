# User Model
# 用户模型 - 支持 candidate/interviewer/system 三种角色
import enum
from typing import Optional, List

from sqlalchemy import Column, Integer, String, Boolean, Enum as SQLEnum, DateTime
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.core.database import Base


class UserRole(str, enum.Enum):
    """User roles - must match conventions.md"""

    CANDIDATE = "candidate"
    INTERVIEWER = "interviewer"
    SYSTEM = "system"


class User(Base):
    """User model for authentication and authorization"""

    __tablename__ = "users"
    __table_args__ = {"extend_existing": True}

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String(255), unique=True, index=True, nullable=False)
    username = Column(String(100), unique=True, index=True, nullable=False)
    hashed_password = Column(String(255), nullable=False)
    full_name = Column(String(200), nullable=True)
    role = Column(SQLEnum(UserRole), default=UserRole.CANDIDATE, nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    is_superuser = Column(Boolean, default=False, nullable=False)
    created_at = Column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )
    password_changed_at = Column(DateTime(timezone=True), nullable=True)

    # Category field for job category preference (nullable, default NULL)
    category = Column(String(50), nullable=True, default=None)

    # 反向关系 - ResumeGenerationSession
    generation_sessions = relationship(
        "ResumeGenerationSession",
        back_populates="user",
        cascade="all, delete-orphan",
    )

    # 反向关系 - Interview
    interviews = relationship(
        "Interview",
        back_populates="user",
        cascade="all, delete-orphan",
    )

    password_reset_tokens = relationship(
        "PasswordResetToken",
        back_populates="user",
        cascade="all, delete-orphan",
    )

    # 反向关系 - UserFavoriteJob
    favorite_jobs = relationship(
        "UserFavoriteJob",
        back_populates="user",
        cascade="all, delete-orphan",
    )

    def __repr__(self):
        return f"<User(id={self.id}, email='{self.email}', role='{self.role.value}')>"
