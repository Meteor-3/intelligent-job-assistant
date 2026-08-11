# Interview History Router
# 面试历史REST API路由
# 提供列表、详情、删除功能

from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.security import OAuth2PasswordBearer
from pydantic import BaseModel, ConfigDict
from sqlalchemy.orm import Session

from app.core.database import SessionLocal
from app.core.security import decode_access_token
from app.models.interview import Interview, InterviewMessage
from app.services.interview_service import InterviewService


router = APIRouter(prefix="/interviews", tags=["面试历史"])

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


# ============ Schemas ============


class InterviewMessageResponse(BaseModel):
    """面试消息响应"""

    model_config = ConfigDict(from_attributes=True)

    id: int
    interview_id: int
    role: str
    content: str
    question_id: Optional[int] = None
    is_follow_up: bool = False
    score: Optional[float] = None
    feedback: Optional[str] = None
    created_at: Optional[str] = None

class InterviewDetailResponse(BaseModel):
    """面试详情响应（含消息列表）"""

    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    resume_id: Optional[int] = None
    status: str
    current_question_idx: int
    started_at: Optional[str] = None
    completed_at: Optional[str] = None
    score: Optional[float] = None
    question_count: int
    categories: Optional[List[str]] = None
    created_at: Optional[str] = None
    updated_at: Optional[str] = None
    messages: List[InterviewMessageResponse] = []

class InterviewListResponse(BaseModel):
    """面试列表响应"""

    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    resume_id: Optional[int] = None
    status: str
    current_question_idx: int
    started_at: Optional[str] = None
    completed_at: Optional[str] = None
    score: Optional[float] = None
    question_count: int
    categories: Optional[List[str]] = None
    created_at: Optional[str] = None
    updated_at: Optional[str] = None

class PaginatedInterviewListResponse(BaseModel):
    """分页面试列表响应"""

    total: int
    skip: int
    limit: int
    items: List[InterviewListResponse]


class DeleteResponse(BaseModel):
    """删除响应"""

    message: str


# ============ Routes ============


@router.get("", response_model=PaginatedInterviewListResponse)
async def list_interviews(
    skip: int = Query(0, ge=0, description="跳过记录数"),
    limit: int = Query(20, ge=1, le=100, description="返回记录数"),
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    """
    获取用户的面试历史列表（分页）

    - skip: 跳过记录数（用于分页）
    - limit: 返回记录数（默认20，最大100）
    """
    service = InterviewService(db)

    # 获取总数
    total = db.query(Interview).filter(Interview.user_id == user_id).count()

    # 获取分页列表
    interviews = (
        db.query(Interview)
        .filter(Interview.user_id == user_id)
        .order_by(Interview.created_at.desc())
        .offset(skip)
        .limit(limit)
        .all()
    )

    return PaginatedInterviewListResponse(
        total=total,
        skip=skip,
        limit=limit,
        items=[InterviewListResponse(**i.to_dict()) for i in interviews],
    )


@router.get("/{interview_id}", response_model=InterviewDetailResponse)
async def get_interview_detail(
    interview_id: int,
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    """
    获取面试详情（含消息列表）

    返回完整的面试信息以及所有消息记录
    """
    service = InterviewService(db)
    interview = service.get_interview(interview_id)

    if not interview:
        raise HTTPException(status_code=404, detail="面试不存在")

    if interview.user_id != user_id:
        raise HTTPException(status_code=403, detail="无权访问此面试")

    # 获取消息列表
    messages = service.get_messages(interview_id)

    # 构建响应
    response_data = interview.to_dict()
    response_data["messages"] = [
        InterviewMessageResponse(**m.to_dict()) for m in messages
    ]

    return InterviewDetailResponse(**response_data)


@router.delete("/{interview_id}", response_model=DeleteResponse)
async def delete_interview(
    interview_id: int,
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    """
    删除面试记录

    同时删除关联的所有消息记录（Cascade Delete）
    """
    service = InterviewService(db)
    interview = service.get_interview(interview_id)

    if not interview:
        raise HTTPException(status_code=404, detail="面试不存在")

    if interview.user_id != user_id:
        raise HTTPException(status_code=403, detail="无权删除此面试")

    # 删除面试（由于Interview模型中messages设置了cascade="all, delete-orphan"，
    # 删除Interview会自动删除关联的InterviewMessage）
    db.delete(interview)
    db.commit()

    return DeleteResponse(message="面试记录已删除")
