# UserFavoriteJob Model
# 用户收藏岗位模型

from datetime import datetime

from sqlalchemy import Column, Integer, String, DateTime, UniqueConstraint, ForeignKey
from sqlalchemy.orm import relationship

from app.core.database import Base


class UserFavoriteJob(Base):
    """用户收藏岗位关联表"""

    __tablename__ = "user_favorite_jobs"
    __table_args__ = (
        UniqueConstraint("user_id", "template_id", name="uq_user_favorite_job"),
        {"extend_existing": True},
    )

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    template_id = Column(String(255), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)

    # 关系
    user = relationship("User", back_populates="favorite_jobs")

    def __repr__(self):
        return f"<UserFavoriteJob(user_id={self.user_id}, template_id='{self.template_id}')>"
