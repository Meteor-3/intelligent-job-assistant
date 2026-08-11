# JobDescription Database Model
# 职位描述（JD）数据库模型

from datetime import datetime
from typing import Optional, Dict, Any, List

from sqlalchemy import Column, Integer, String, DateTime, Text, JSON, Float
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.core.datetime_utils import serialize_utc_datetime, utc_now_naive


class JobDescription(Base):
    """Job Description model for storing job postings."""

    __tablename__ = "job_descriptions"
    __table_args__ = {"extend_existing": True}

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)

    # Basic info
    title: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    company: Mapped[str] = mapped_column(String(255), nullable=False)

    # Structured requirements
    required_skills: Mapped[List[str]] = mapped_column(
        JSON, default=list, nullable=False
    )  # 必需技能列表
    preferred_skills: Mapped[Optional[List[str]]] = mapped_column(
        JSON, nullable=True
    )  # 优先技能列表

    # Experience requirements
    experience_years_min: Mapped[Optional[int]] = mapped_column(
        Integer, nullable=True
    )  # 最低经验年限
    experience_years_max: Mapped[Optional[int]] = mapped_column(
        Integer, nullable=True
    )  # 最高经验年限（如有）

    # Education requirements
    education_level: Mapped[Optional[str]] = mapped_column(
        String(50), nullable=True
    )  # 学历要求：high_school, associate, bachelor, master, phd, any
    education_major: Mapped[Optional[List[str]]] = mapped_column(
        JSON, nullable=True
    )  # 专业要求列表

    # Salary range
    salary_min: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    salary_max: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    salary_currency: Mapped[Optional[str]] = mapped_column(
        String(10), nullable=True, default="CNY"
    )

    # Location
    location: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    remote_allowed: Mapped[Optional[bool]] = mapped_column(default=False, nullable=True)

    # Original description
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # User association (who created this JD)
    user_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)

    # Timestamps
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now_naive)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=utc_now_naive, onupdate=utc_now_naive
    )

    # Category field for job category (nullable)
    category: Mapped[Optional[str]] = mapped_column(
        String(50), nullable=True, default=None
    )

    # 反向关系 - MatchResult
    match_results = relationship(
        "MatchResult",
        back_populates="job_description",
        cascade="all, delete-orphan",
    )

    def __repr__(self) -> str:
        return f"<JobDescription(id={self.id}, title={self.title}, company={self.company})>"

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            "id": self.id,
            "title": self.title,
            "company": self.company,
            "required_skills": self.required_skills,
            "preferred_skills": self.preferred_skills,
            "experience_years_min": self.experience_years_min,
            "experience_years_max": self.experience_years_max,
            "education_level": self.education_level,
            "education_major": self.education_major,
            "salary_min": self.salary_min,
            "salary_max": self.salary_max,
            "salary_currency": self.salary_currency,
            "location": self.location,
            "remote_allowed": self.remote_allowed,
            "description": self.description,
            "user_id": self.user_id,
            "category": self.category,
            "created_at": serialize_utc_datetime(self.created_at),
            "updated_at": serialize_utc_datetime(self.updated_at),
        }

    def get_all_skills(self) -> List[str]:
        """Get all skills (required + preferred)."""
        skills = list(self.required_skills or [])
        if self.preferred_skills:
            skills.extend(self.preferred_skills)
        return skills

    def get_experience_text(self) -> str:
        """Get formatted experience requirement text."""
        if self.experience_years_min is None and self.experience_years_max is None:
            return "经验不限"
        if self.experience_years_max is None:
            return f"{self.experience_years_min}年以上"
        if self.experience_years_min is None:
            return f"{self.experience_years_max}年以下"
        if self.experience_years_min == self.experience_years_max:
            return f"{self.experience_years_min}年"
        return f"{self.experience_years_min}-{self.experience_years_max}年"

    def get_education_text(self) -> str:
        """Get formatted education requirement text."""
        level_map = {
            "high_school": "高中",
            "associate": "大专",
            "bachelor": "本科",
            "master": "硕士",
            "phd": "博士",
            "any": "学历不限",
        }
        level = level_map.get(self.education_level or "any", "学历不限")
        if self.education_major:
            majors = ",".join(self.education_major[:3])
            if len(self.education_major) > 3:
                majors += "..."
            return f"{level}({majors})"
        return level
