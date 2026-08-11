# Job Description Schemas
# 职位描述 Pydantic 数据模型

from datetime import datetime
from typing import Optional, Dict, Any, List
from pydantic import BaseModel, Field, field_serializer

from app.core.datetime_utils import serialize_utc_datetime
from app.schemas.job_category import JobCategoryId


# ============== Base Schemas ==============


class JobDescriptionBase(BaseModel):
    """Base JD schema with common fields."""

    title: str = Field(..., description="职位名称")
    company: str = Field(..., description="公司名称")


# ============== Request Schemas ==============


class JobDescriptionCreate(BaseModel):
    """Schema for creating a new job description."""

    title: str = Field(..., min_length=1, max_length=255, description="职位名称")
    company: str = Field(..., min_length=1, max_length=255, description="公司名称")
    category: Optional[JobCategoryId] = Field(default=None, description="岗位簇")
    required_skills: List[str] = Field(default_factory=list, description="必需技能列表")
    preferred_skills: Optional[List[str]] = Field(
        default=None, description="优先技能列表"
    )
    experience_years_min: Optional[int] = Field(
        default=None, ge=0, le=50, description="最低经验年限"
    )
    experience_years_max: Optional[int] = Field(
        default=None, ge=0, le=50, description="最高经验年限"
    )
    education_level: Optional[str] = Field(
        default=None,
        pattern="^(high_school|associate|bachelor|master|phd|any)$",
        description="学历要求: high_school/associate/bachelor/master/phd/any",
    )
    education_major: Optional[List[str]] = Field(
        default=None, description="专业要求列表"
    )
    salary_min: Optional[int] = Field(default=None, ge=0, description="最低薪资")
    salary_max: Optional[int] = Field(default=None, ge=0, description="最高薪资")
    salary_currency: Optional[str] = Field(default="CNY", description="薪资货币")
    location: Optional[str] = Field(
        default=None, max_length=255, description="工作地点"
    )
    remote_allowed: Optional[bool] = Field(default=False, description="是否接受远程")
    description: Optional[str] = Field(default=None, description="职位描述原文")


class JobDescriptionUpdate(BaseModel):
    """Schema for updating job description."""

    title: Optional[str] = Field(default=None, max_length=255)
    company: Optional[str] = Field(default=None, max_length=255)
    category: Optional[JobCategoryId] = None
    required_skills: Optional[List[str]] = None
    preferred_skills: Optional[List[str]] = None
    experience_years_min: Optional[int] = Field(default=None, ge=0, le=50)
    experience_years_max: Optional[int] = Field(default=None, ge=0, le=50)
    education_level: Optional[str] = Field(
        default=None, pattern="^(high_school|associate|bachelor|master|phd|any)$"
    )
    education_major: Optional[List[str]] = None
    salary_min: Optional[int] = Field(default=None, ge=0)
    salary_max: Optional[int] = Field(default=None, ge=0)
    salary_currency: Optional[str] = None
    location: Optional[str] = Field(default=None, max_length=255)
    remote_allowed: Optional[bool] = None
    description: Optional[str] = None


class JobMatchRequest(BaseModel):
    """Schema for requesting a job-resume match."""

    resume_id: int = Field(..., description="简历ID")


class JobMatchBatchRequest(BaseModel):
    """Schema for batch matching multiple jobs to a resume."""

    resume_id: int = Field(..., description="简历ID")
    job_ids: Optional[List[int]] = Field(
        default=None, description="指定JD ID列表，为空则匹配所有"
    )


# ============== Response Schemas ==============


class JobDescriptionResponse(BaseModel):
    """Schema for job description response."""

    id: int
    title: str
    company: str
    category: Optional[JobCategoryId] = None
    required_skills: List[str]
    preferred_skills: Optional[List[str]] = None
    experience_years_min: Optional[int] = None
    experience_years_max: Optional[int] = None
    education_level: Optional[str] = None
    education_major: Optional[List[str]] = None
    salary_min: Optional[int] = None
    salary_max: Optional[int] = None
    salary_currency: Optional[str] = None
    location: Optional[str] = None
    remote_allowed: Optional[bool] = None
    description: Optional[str] = None
    user_id: int
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}

    @field_serializer("created_at", "updated_at")
    def serialize_datetimes(self, value: Optional[datetime]) -> Optional[str]:
        return serialize_utc_datetime(value)


class JobDescriptionListResponse(BaseModel):
    """Schema for job description list response."""

    items: List[JobDescriptionResponse]
    total: int
    page: int
    page_size: int


class SkillMatchDetail(BaseModel):
    """技能匹配详情"""

    matched_required: List[str] = Field(
        default_factory=list, description="匹配的必需技能"
    )
    matched_preferred: List[str] = Field(
        default_factory=list, description="匹配的优先技能"
    )
    missing_required: List[str] = Field(
        default_factory=list, description="缺失的必需技能"
    )
    missing_preferred: List[str] = Field(
        default_factory=list, description="缺失的优先技能"
    )


class ExperienceMatchDetail(BaseModel):
    """经验匹配详情"""

    candidate_years: int = Field(..., description="候选人工作年限")
    required_min: Optional[int] = None
    required_max: Optional[int] = None
    match_status: str = Field(..., description="匹配状态: match/under/over/unknown")


class EducationMatchDetail(BaseModel):
    """学历匹配详情"""

    candidate_level: str = Field(..., description="候选人学历")
    required_level: Optional[str] = None
    match_status: str = Field(..., description="匹配状态: match/under/unknown")


class MatchSuggestions(BaseModel):
    """润色建议"""

    skill_suggestions: List[str] = Field(default_factory=list, description="技能建议")
    experience_suggestions: List[str] = Field(
        default_factory=list, description="经验建议"
    )
    education_suggestions: List[str] = Field(
        default_factory=list, description="学历建议"
    )
    overall_suggestions: List[str] = Field(default_factory=list, description="综合建议")


class MatchResultResponse(BaseModel):
    """Schema for match result response."""

    id: int
    job_id: int
    resume_id: int
    match_score: float = Field(..., description="总匹配分数(0-100)")
    skills_score: Optional[float] = None
    experience_score: Optional[float] = None
    education_score: Optional[float] = None
    overall_score: Optional[float] = None

    # 匹配详情
    skill_match: SkillMatchDetail
    experience_match: ExperienceMatchDetail
    education_match: EducationMatchDetail

    # 建议
    suggestions: MatchSuggestions

    # 分析详情（可选，用于调试）
    analysis_details: Optional[Dict[str, Any]] = None

    created_at: datetime

    model_config = {"from_attributes": True}

    @field_serializer("created_at")
    def serialize_created_at(self, value: Optional[datetime]) -> Optional[str]:
        return serialize_utc_datetime(value)


class MatchResultSummary(BaseModel):
    """匹配结果摘要"""

    id: int
    job_id: int
    job_title: str
    company: str
    match_score: float
    matched_skills_count: int
    missing_skills_count: int
    key_suggestions: List[str]


class MatchResultListResponse(BaseModel):
    """Schema for match result list response."""

    items: List[MatchResultSummary]
    total: int
    resume_id: int


class MatchComparisonResponse(BaseModel):
    """多职位匹配对比响应"""

    resume_id: int
    comparisons: List[MatchResultSummary]


class JobDeleteResponse(BaseModel):
    """Schema for job delete response."""

    id: int
    message: str
