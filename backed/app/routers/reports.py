# Reports Router
# 复盘报告路由

from typing import Optional, Dict

from fastapi import APIRouter, Depends, HTTPException, status, Query
from fastapi.security import OAuth2PasswordBearer
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from pydantic import BaseModel, Field, ConfigDict

from app.core.database import SessionLocal
from app.core.security import decode_access_token
from app.services.report_service import ReportService


router = APIRouter(prefix="/reports", tags=["复盘报告"])
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login")


def get_db():
    """获取数据库会话"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def get_current_user_id(token: str = Depends(oauth2_scheme)) -> int:
    """从token获取当前用户ID"""
    try:
        payload = decode_access_token(token)
        if payload is None:
            raise ValueError("invalid token payload")

        user_id = payload.get("sub")
        if user_id is None:
            raise ValueError("missing user id")

        return int(user_id)
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="无效的认证凭据",
        )


class InterviewDetail(BaseModel):
    """面试详情项"""

    role: str
    content: str
    question_id: Optional[int]
    parent_question_id: Optional[int]
    question_category: Optional[str]
    score: Optional[float]
    feedback: Optional[str]
    is_follow_up: bool
    created_at: Optional[str]


class TargetJobContext(BaseModel):
    id: int
    title: str
    company: str
    required_skills: list
    preferred_skills: Optional[list]
    experience_years_min: Optional[int]
    experience_years_max: Optional[int]
    education_level: Optional[str]
    education_major: Optional[list]
    salary_min: Optional[int]
    salary_max: Optional[int]
    salary_currency: Optional[str]
    location: Optional[str]
    remote_allowed: Optional[bool]
    description: Optional[str]
    user_id: int
    category: Optional[str]
    created_at: Optional[str]
    updated_at: Optional[str]


class MatchSummary(BaseModel):
    id: int
    job_id: int
    resume_id: int
    match_score: float
    skills_score: Optional[float]
    experience_score: Optional[float]
    education_score: Optional[float]
    overall_score: Optional[float]
    matched_required_skills: list
    matched_preferred_skills: Optional[list]
    missing_required_skills: list
    missing_preferred_skills: Optional[list]


class ReportResponse(BaseModel):
    """复盘报告响应"""
    model_config = ConfigDict(populate_by_name=True)

    interviewId: int = Field(alias="interview_id")
    userId: int = Field(alias="user_id")
    status: str
    totalScore: float = Field(alias="total_score")
    skillScores: dict = Field(alias="skill_scores")
    categoryScores: dict = Field(alias="category_scores")
    suggestions: list
    answerCount: int = Field(alias="answer_count")
    evaluatedCount: int = Field(alias="evaluated_count")
    followUpCount: int = Field(alias="follow_up_count")
    scoreDistribution: Dict[str, int] = Field(alias="score_distribution")
    durationMinutes: int = Field(alias="duration_minutes")
    startedAt: Optional[str] = Field(alias="started_at")
    completedAt: Optional[str] = Field(alias="completed_at")
    interviewDetails: list = Field(alias="interview_details")
    targetJob: Optional[TargetJobContext] = Field(alias="target_job", default=None)
    matchSummary: Optional[MatchSummary] = Field(alias="match_summary", default=None)

@router.get("/interview/{interview_id}", response_model=ReportResponse)
async def get_interview_report(
    interview_id: int,
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    """
    获取面试复盘报告

    Args:
        interview_id: 面试ID

    Returns:
        复盘报告数据，包含总分、各技能维度评分、建议和面试详情

    Raises:
        HTTPException: 面试不存在或无权限访问
    """
    service = ReportService(db)
    report_data = service.get_report_data(interview_id, user_id)

    if not report_data:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="面试不存在或无权限访问",
        )

    return ReportResponse(**report_data)


@router.get("/interview/{interview_id}/export")
async def export_interview_report_pdf(
    interview_id: int,
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    """
    导出面试复盘报告为PDF

    Args:
        interview_id: 面试ID

    Returns:
        PDF文件流，文件名格式: interview_report_{interview_id}.pdf

    Raises:
        HTTPException: 面试不存在、无权限访问或PDF生成失败
    """
    service = ReportService(db)

    # 生成PDF
    pdf_bytes = service.generate_pdf_report(
        interview_id=interview_id,
        user_id=user_id,
        user_name="候选人",  # 可以从用户信息获取
    )

    if not pdf_bytes:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="面试不存在或无权限访问",
        )

    # 返回PDF文件流
    filename = f"interview_report_{interview_id}.pdf"

    return StreamingResponse(
        iter([pdf_bytes]),
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Content-Type": "application/pdf",
        },
    )


@router.get("/interview/{interview_id}/statistics")
async def get_interview_report_statistics(
    interview_id: int,
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    """
    获取面试报告统计信息（简化版，不含详细对话）

    Args:
        interview_id: 面试ID

    Returns:
        简化的统计信息，适合列表展示

    Raises:
        HTTPException: 面试不存在或无权限访问
    """
    service = ReportService(db)
    report_data = service.get_report_data(interview_id, user_id)

    if not report_data:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="面试不存在或无权限访问",
        )

    # 返回简化版数据（不含详细对话）
    return {
        "interview_id": report_data["interview_id"],
        "status": report_data["status"],
        "total_score": report_data["total_score"],
        "skill_scores": report_data["skill_scores"],
        "suggestions_count": len(report_data["suggestions"]),
        "answer_count": report_data["answer_count"],
        "evaluated_count": report_data["evaluated_count"],
        "duration_minutes": report_data["duration_minutes"],
        "completed_at": report_data["completed_at"],
    }
