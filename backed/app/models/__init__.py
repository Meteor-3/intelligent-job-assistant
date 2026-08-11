from app.models.user import User, UserRole
from app.models.resume import Resume
# DEPRECATED: 简历生成功能已弃用，保留模型仅用于已有数据兼容
from app.models.resume_generation_session import (
    ResumeGenerationSession,
    GenerationState,
)
from app.models.interview import (
    Interview,
    InterviewMessage,
    InterviewStatus,
    MessageRole,
)
from app.models.job_description import JobDescription
from app.models.match_result import MatchResult
from app.models.password_reset_token import PasswordResetToken
from app.models.user_favorite_job import UserFavoriteJob

__all__ = [
    "User",
    "UserRole",
    "Resume",
    "ResumeGenerationSession",
    "GenerationState",
    "Interview",
    "InterviewMessage",
    "InterviewStatus",
    "MessageRole",
    "JobDescription",
    "MatchResult",
    "PasswordResetToken",
    "UserFavoriteJob",
]
