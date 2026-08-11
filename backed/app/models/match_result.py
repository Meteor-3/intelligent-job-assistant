# MatchResult Database Model
# 匹配结果数据库模型

from datetime import datetime
from typing import Optional, Dict, Any, List

from sqlalchemy import Column, Integer, String, DateTime, Text, JSON, Float, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.core.datetime_utils import serialize_utc_datetime, utc_now_naive


def normalize_suggestions_payload(suggestions: Any) -> Dict[str, List[str]]:
    """Normalize legacy/new suggestions payloads to the structured dict shape."""
    empty = {
        "skill_suggestions": [],
        "experience_suggestions": [],
        "education_suggestions": [],
        "overall_suggestions": [],
    }

    if isinstance(suggestions, dict):
        normalized = dict(empty)
        for key in normalized:
            value = suggestions.get(key, [])
            normalized[key] = value if isinstance(value, list) else []
        return normalized

    if isinstance(suggestions, list):
        normalized = dict(empty)
        normalized["overall_suggestions"] = [item for item in suggestions if isinstance(item, str)]
        return normalized

    return dict(empty)


def get_key_suggestions(suggestions: Any, limit: int = 3) -> List[str]:
    """Get top suggestions from either structured dict payloads or legacy list payloads."""
    normalized = normalize_suggestions_payload(suggestions)
    all_suggestions: List[str] = []
    all_suggestions.extend(normalized.get("skill_suggestions", []))
    all_suggestions.extend(normalized.get("experience_suggestions", []))
    all_suggestions.extend(normalized.get("education_suggestions", []))
    all_suggestions.extend(normalized.get("overall_suggestions", []))
    return all_suggestions[:limit]


class MatchResult(Base):
    """Match result model for storing JD-Resume matching results."""

    __tablename__ = "match_results"
    __table_args__ = {"extend_existing": True}

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)

    # Foreign keys
    job_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("job_descriptions.id", ondelete="CASCADE"), nullable=False
    )
    resume_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("resumes.id", ondelete="CASCADE"), nullable=False
    )

    # Overall match score (0-100)
    match_score: Mapped[float] = mapped_column(Float, nullable=False)

    # Component scores (0-100 each)
    skills_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    experience_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    education_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    overall_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    # Skill matching details
    matched_required_skills: Mapped[List[str]] = mapped_column(
        JSON, default=list, nullable=False
    )  # 匹配的必需技能
    matched_preferred_skills: Mapped[Optional[List[str]]] = mapped_column(
        JSON, nullable=True
    )  # 匹配的优先技能
    missing_required_skills: Mapped[List[str]] = mapped_column(
        JSON, default=list, nullable=False
    )  # 缺失的必需技能
    missing_preferred_skills: Mapped[Optional[List[str]]] = mapped_column(
        JSON, nullable=True
    )  # 缺失的优先技能

    # Experience matching details
    candidate_experience_years: Mapped[Optional[int]] = mapped_column(
        Integer, nullable=True
    )  # 候选人的实际工作年限
    experience_match_status: Mapped[Optional[str]] = mapped_column(
        String(20), nullable=True
    )  # 经验匹配状态: match, under, over

    # Education matching details
    candidate_education_level: Mapped[Optional[str]] = mapped_column(
        String(50), nullable=True
    )  # 候选人的学历
    education_match_status: Mapped[Optional[str]] = mapped_column(
        String(20), nullable=True
    )  # 学历匹配状态: match, under

    # Polishing suggestions (structured)
    suggestions: Mapped[Dict[str, Any]] = mapped_column(
        JSON, default=dict, nullable=False
    )
    # Structure:
    # {
    #   "skill_suggestions": ["建议1", "建议2"],
    #   "experience_suggestions": ["建议1"],
    #   "education_suggestions": ["建议1"],
    #   "overall_suggestions": ["建议1"]
    # }

    # Analysis details for explainability
    analysis_details: Mapped[Optional[Dict[str, Any]]] = mapped_column(
        JSON, nullable=True
    )
    # Structure:
    # {
    #   "skills_analysis": {
    #     "matched_keywords": [{"skill": "Python", "relevance": 0.9}],
    #     "partial_matches": [{"jd_skill": "React", "resume_skill": "前端开发"}]
    #   },
    #   "experience_analysis": {...},
    #   "scoring_breakdown": {...}
    # }

    # Timestamps
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now_naive)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=utc_now_naive, onupdate=utc_now_naive
    )

    # 关系
    job_description = relationship(
        "JobDescription",
        back_populates="match_results",
    )

    def __repr__(self) -> str:
        return f"<MatchResult(id={self.id}, job_id={self.job_id}, resume_id={self.resume_id}, score={self.match_score:.1f})>"

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            "id": self.id,
            "job_id": self.job_id,
            "resume_id": self.resume_id,
            "match_score": round(self.match_score, 1),
            "skills_score": round(self.skills_score, 1) if self.skills_score else None,
            "experience_score": round(self.experience_score, 1)
            if self.experience_score
            else None,
            "education_score": round(self.education_score, 1)
            if self.education_score
            else None,
            "overall_score": round(self.overall_score, 1)
            if self.overall_score
            else None,
            "matched_required_skills": self.matched_required_skills,
            "matched_preferred_skills": self.matched_preferred_skills,
            "missing_required_skills": self.missing_required_skills,
            "missing_preferred_skills": self.missing_preferred_skills,
            "candidate_experience_years": self.candidate_experience_years,
            "experience_match_status": self.experience_match_status,
            "candidate_education_level": self.candidate_education_level,
            "education_match_status": self.education_match_status,
            "suggestions": self.suggestions,
            "analysis_details": self.analysis_details,
            "created_at": serialize_utc_datetime(self.created_at),
            "updated_at": serialize_utc_datetime(self.updated_at),
        }

    def get_summary(self) -> Dict[str, Any]:
        """Get a summary of the match result."""
        return {
            "id": self.id,
            "match_score": round(self.match_score, 1),
            "matched_skills_count": len(self.matched_required_skills)
            + len(self.matched_preferred_skills or []),
            "missing_skills_count": len(self.missing_required_skills)
            + len(self.missing_preferred_skills or []),
            "key_suggestions": self._get_key_suggestions(),
        }

    def _get_key_suggestions(self) -> List[str]:
        """Get top 3 key suggestions."""
        return get_key_suggestions(self.suggestions, limit=3)
