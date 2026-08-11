# Interview Database Models
# 面试系统数据库模型

import json
from datetime import datetime
from typing import Optional, List, Dict, Any, TYPE_CHECKING
from enum import Enum

from sqlalchemy import (
    Column,
    Integer,
    String,
    DateTime,
    Text,
    JSON,
    Boolean,
    ForeignKey,
    Float,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.core.datetime_utils import serialize_utc_datetime, utc_now_naive

if TYPE_CHECKING:
    from app.models.user import User


class InterviewStatus(str, Enum):
    """面试状态枚举"""

    PENDING = "pending"  # 待开始
    IN_PROGRESS = "in_progress"  # 进行中
    COMPLETED = "completed"  # 已完成
    CANCELLED = "cancelled"  # 已取消


class Interview(Base):
    """面试会话模型"""

    __tablename__ = "interviews"
    __table_args__ = {"extend_existing": True}

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)

    # 关联用户和简历
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id"), nullable=False, index=True
    )
    resume_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("resumes.id"), nullable=True
    )
    job_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    match_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

    # 面试状态
    status: Mapped[str] = mapped_column(
        String(20),
        default=InterviewStatus.PENDING.value,
        nullable=False,
    )
    current_question_idx: Mapped[int] = mapped_column(Integer, default=0)

    # 时间记录
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)

    # 面试结果
    score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)  # 0-100分

    # 面试配置
    question_count: Mapped[int] = mapped_column(Integer, default=10)  # 题目数量
    categories: Mapped[Optional[List[str]]] = mapped_column(
        JSON, nullable=True
    )  # 指定分类（题库分类）

    # Job category field for interview (nullable) - distinct from categories
    job_category: Mapped[Optional[str]] = mapped_column(
        String(50), nullable=True, default=None
    )

    # 时间戳
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now_naive)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=utc_now_naive, onupdate=utc_now_naive
    )

    # 关系
    messages: Mapped[List["InterviewMessage"]] = relationship(
        "InterviewMessage", back_populates="interview", cascade="all, delete-orphan"
    )

    # 反向关系 - User
    user: Mapped["User"] = relationship("User", back_populates="interviews")

    def __repr__(self) -> str:
        return (
            f"<Interview(id={self.id}, user_id={self.user_id}, status={self.status})>"
        )

    @staticmethod
    def _serialize_datetime(value: Optional[datetime]) -> Optional[str]:
        if not value:
            return None

        return serialize_utc_datetime(value)

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "id": self.id,
            "user_id": self.user_id,
            "resume_id": self.resume_id,
            "job_id": self.job_id,
            "match_id": self.match_id,
            "status": self.status,
            "current_question_idx": self.current_question_idx,
            "started_at": self._serialize_datetime(self.started_at),
            "completed_at": self._serialize_datetime(self.completed_at),
            "score": self.score,
            "question_count": self.question_count,
            "categories": self.categories,
            "job_category": self.job_category,
            "created_at": self._serialize_datetime(self.created_at),
            "updated_at": self._serialize_datetime(self.updated_at),
        }


class MessageRole(str, Enum):
    """消息角色枚举 - 注意候选人使用candidate而非user"""

    CANDIDATE = "candidate"  # 候选人
    INTERVIEWER = "interviewer"  # 面试官
    SYSTEM = "system"  # 系统


class InterviewMessage(Base):
    """面试消息模型"""

    __tablename__ = "interview_messages"
    __table_args__ = {"extend_existing": True}

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)

    # 关联面试
    interview_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("interviews.id"), nullable=False, index=True
    )

    # 消息内容
    role: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
    )  # candidate, interviewer, system
    content: Mapped[str] = mapped_column(Text, nullable=False)

    # 关联题目
    question_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    parent_question_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    question_category: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    is_follow_up: Mapped[bool] = mapped_column(Boolean, default=False)  # 是否是追问
    question_source: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)

    # 评分（仅对候选人回答有效）
    score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)  # 0-100分
    feedback: Mapped[Optional[str]] = mapped_column(Text, nullable=True)  # 反馈
    evaluation_source: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)
    evaluation_breakdown: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    evaluation_confidence: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)

    # 时间戳
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now_naive)

    # 关系
    interview: Mapped["Interview"] = relationship(
        "Interview", back_populates="messages"
    )

    def __repr__(self) -> str:
        return f"<InterviewMessage(id={self.id}, role={self.role}, interview_id={self.interview_id})>"

    @staticmethod
    def _serialize_datetime(value: Optional[datetime]) -> Optional[str]:
        if not value:
            return None

        return serialize_utc_datetime(value)

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "id": self.id,
            "interview_id": self.interview_id,
            "role": self.role,
            "content": self.content,
            "question_id": self.question_id,
            "parent_question_id": self.parent_question_id,
            "question_category": self.question_category,
            "is_follow_up": self.is_follow_up,
            "question_source": self.question_source,
            "score": self.score,
            "feedback": self.feedback,
            "evaluation_source": self.evaluation_source,
            "evaluation_breakdown": json.loads(self.evaluation_breakdown)
            if self.evaluation_breakdown
            else None,
            "evaluation_confidence": self.evaluation_confidence,
            "created_at": self._serialize_datetime(self.created_at),
        }
