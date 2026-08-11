# Resume Generator Router
# 简历生成路由 - 已弃用，前端无入口，保留代码仅供后续参考

import json
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, status, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.models.user import User
from app.routers.auth import get_current_user
from app.core.database import get_db
from app.core.datetime_utils import serialize_utc_datetime
from app.core.logger import setup_logger
from app.models.resume_generation_session import (
    ResumeGenerationSession,
    GenerationState,
)
from app.services.resume_generator_service import ResumeGeneratorService

logger = setup_logger(__name__)

router = APIRouter(
    prefix="/resume-generator",
    tags=["简历生成"],
    responses={404: {"description": "Not found"}},
)


# ============== 请求/响应模型 ==============

from pydantic import BaseModel


class ChatRequest(BaseModel):
    """对话请求"""

    message: str
    session_id: Optional[int] = None


class ChatResponse(BaseModel):
    """对话响应（非流式）"""

    session_id: int
    status: str
    progress: dict
    message: str


class PreviewResponse(BaseModel):
    """预览响应"""

    status: str
    resume: Optional[dict] = None
    collected_data: Optional[dict] = None
    progress: dict


class ExportRequest(BaseModel):
    """导出请求"""

    format: str = "json"  # json, markdown, html


class ExportResponse(BaseModel):
    """导出响应"""

    format: str
    content: str
    filename: str


class SaveRequest(BaseModel):
    """保存请求"""

    title: Optional[str] = None


class SaveResponse(BaseModel):
    """保存响应"""

    resume_id: int
    title: str
    message: str


class SessionListResponse(BaseModel):
    """会话列表响应"""

    id: int
    title: str
    status: str
    progress_percent: int
    created_at: str
    updated_at: str


def _user_id(current_user: User) -> int:
    return int(getattr(current_user, "id"))


def _ensure_session_access(
    session: ResumeGenerationSession, current_user: User
) -> None:
    if int(getattr(session, "user_id")) != _user_id(current_user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="无权访问此会话"
        )


# ============== 路由端点 ==============


@router.post("/chat", response_class=StreamingResponse)
async def chat(
    request: ChatRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """简历生成对话 - 流式返回 (SSE)

    通过SSE流式返回AI响应，每轮对话自动保存到数据库。

    **SSE事件类型:**
    - `chunk`: AI生成的内容片段
    - `done`: 生成完成，包含进度信息

    **请求示例:**
    ```json
    {
        "message": "你好，我想创建一份简历",
        "session_id": null  // 首次对话不传，后续必传
    }
    ```

    **SSE响应示例:**
    ```
    data: {"type": "chunk", "content": "你好"}\n\n
    data: {"type": "chunk", "content": "！"}\n\n
    data: {"type": "done", "progress": {...}}\n\n
    ```
    """
    service = ResumeGeneratorService(db)

    if not request.session_id:
        session = service.get_or_create_session(user_id=_user_id(current_user))
        active_session_id = int(getattr(session, "id"))
    else:
        session = service.get_session(request.session_id)
        if not session:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="会话不存在"
            )
        _ensure_session_access(session, current_user)
        active_session_id = int(request.session_id)

    async def event_generator():
        """SSE事件生成器"""
        try:
            async for content in service.process_message(
                session_id=active_session_id,
                message=request.message,
                user_id=_user_id(current_user),
            ):
                data = json.dumps(
                    {"type": "chunk", "content": content}, ensure_ascii=False
                )
                yield f"data: {data}\n\n"

            session_after = service.get_session(active_session_id)
            progress = session_after.get_progress() if session_after else {}
            status_value = (
                session_after.status.value
                if session_after is not None and getattr(session_after, "status", None)
                else None
            )
            done_data = json.dumps(
                {
                    "type": "done",
                    "session_id": active_session_id,
                    "status": status_value,
                    "progress": progress,
                },
                ensure_ascii=False,
            )
            yield f"data: {done_data}\n\n"
        except Exception as e:
            logger.error(f"SSE error: {e}")
            # 发送错误事件
            error_data = json.dumps(
                {"type": "error", "message": str(e)}, ensure_ascii=False
            )
            yield f"data: {error_data}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",  # 禁用Nginx缓冲
        },
    )


@router.post("/chat/json", response_model=ChatResponse)
async def chat_json(
    request: ChatRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """简历生成对话 - JSON格式返回（非流式）

    用于不支持SSE的客户端，一次性返回完整响应。
    """
    service = ResumeGeneratorService(db)

    # 收集完整响应
    full_content = ""
    final_progress = {}
    if not request.session_id:
        session = service.get_or_create_session(user_id=_user_id(current_user))
        active_session_id = int(getattr(session, "id"))
    else:
        session = service.get_session(request.session_id)
        if not session:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="会话不存在"
            )
        _ensure_session_access(session, current_user)
        active_session_id = int(request.session_id)
    async for event in service.process_message(
        session_id=active_session_id,
        message=request.message,
        user_id=_user_id(current_user),
    ):
        full_content += event

    session_after = service.get_session(active_session_id)
    if session_after:
        final_progress = session_after.get_progress()

    return ChatResponse(
        session_id=active_session_id,
        status="success",
        progress=final_progress,
        message=full_content,
    )


@router.get("/preview", response_model=PreviewResponse)
async def preview(
    session_id: int = Query(..., description="会话ID"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """获取简历预览

    返回当前生成状态:
    - `status`: draft/generated - 草稿/已生成
    - `resume`: 生成的简历内容（如果有）
    - `collected_data`: 已收集的数据（草稿状态）
    - `progress`: 当前进度信息
    """
    service = ResumeGeneratorService(db)
    session = service.get_session(session_id)
    if not session:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="会话不存在")
    _ensure_session_access(session, current_user)
    preview_data = service.get_preview(session_id)

    if not preview_data:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="会话不存在")

    return PreviewResponse(
        status=preview_data["status"],
        resume=preview_data.get("resume"),
        collected_data=preview_data.get("collected_data"),
        progress=preview_data["progress"],
    )


@router.post("/export", response_model=ExportResponse)
async def export_resume(
    request: ExportRequest,
    session_id: int = Query(..., description="会话ID"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """导出简历

    支持格式: json, markdown, html

    **请求示例:**
    ```json
    {
        "format": "markdown"
    }
    ```
    """
    service = ResumeGeneratorService(db)

    # 检查会话是否存在
    session = service.get_session(session_id)
    if not session:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="会话不存在")
    _ensure_session_access(session, current_user)

    # 导出简历
    result = service.export_resume(session_id, format=request.format)

    if not result:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="暂无可导出的简历内容，请先完成对话生成",
        )

    return ExportResponse(
        format=result["format"], content=result["content"], filename=result["filename"]
    )


@router.get("/export/download")
async def export_download(
    session_id: int = Query(..., description="会话ID"),
    format: str = Query("json", description="导出格式: json, markdown, html"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """下载导出的简历文件"""
    from fastapi.responses import PlainTextResponse

    service = ResumeGeneratorService(db)

    session = service.get_session(session_id)
    if not session:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="会话不存在")
    _ensure_session_access(session, current_user)

    result = service.export_resume(session_id, format=format)

    if not result:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="暂无可导出的简历内容"
        )

    # 设置Content-Disposition头，触发下载
    content_type_map = {
        "json": "application/json",
        "markdown": "text/markdown",
        "html": "text/html",
    }

    return PlainTextResponse(
        content=result["content"],
        media_type=content_type_map.get(format, "text/plain"),
        headers={"Content-Disposition": f"attachment; filename={result['filename']}"},
    )


@router.post("/save", response_model=SaveResponse)
async def save_resume(
    request: SaveRequest,
    session_id: int = Query(..., description="会话ID"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """保存简历

    将生成的简历保存到数据库，创建正式的 Resume 记录。

    **请求示例:**
    ```json
    {
        "title": "我的前端开发简历"
    }
    ```
    """
    service = ResumeGeneratorService(db)

    # 检查会话
    session = service.get_session(session_id)
    if not session:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="会话不存在")
    _ensure_session_access(session, current_user)

    # 保存简历
    resume = service.save_resume(
        session_id=session_id, user_id=_user_id(current_user), title=request.title
    )

    if not resume:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="保存失败，请确保已完成简历生成",
        )

    return SaveResponse(
        resume_id=int(getattr(resume, "id")),
        title=str(getattr(resume, "title")),
        message="简历保存成功",
    )


@router.get("/sessions", response_model=list[SessionListResponse])
async def list_sessions(
    current_user: User = Depends(get_current_user),
    skip: int = Query(0, ge=0),
    limit: int = Query(10, ge=1, le=100),
    db: Session = Depends(get_db),
):
    """获取用户的简历生成会话列表"""
    service = ResumeGeneratorService(db)
    sessions = service.get_user_sessions(_user_id(current_user), skip=skip, limit=limit)
    result = []
    for session in sessions:
        progress = session.get_progress()
        result.append(
            SessionListResponse(
                id=int(getattr(session, "id")),
                title=str(getattr(session, "title")),
                status=session.status.value,
                progress_percent=progress["progress_percent"],
                created_at=serialize_utc_datetime(getattr(session, "created_at", None)) or "",
                updated_at=serialize_utc_datetime(getattr(session, "updated_at", None)) or "",
            )
        )

    return result


@router.get("/sessions/{session_id}")
async def get_session_detail(
    session_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """获取会话详情"""
    service = ResumeGeneratorService(db)
    session = service.get_session(session_id)

    if not session:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="会话不存在")
    _ensure_session_access(session, current_user)

    return {
        "id": session.id,
        "title": session.title,
        "status": session.status.value,
        "conversation_history": session.get_conversation_history(),
        "collected_data": session.get_collected_data(),
        "generated_resume": session.get_generated_resume(),
        "progress": session.get_progress(),
        "created_at": serialize_utc_datetime(getattr(session, "created_at", None)),
        "updated_at": serialize_utc_datetime(getattr(session, "updated_at", None)),
        "final_resume_id": session.final_resume_id,
    }


@router.delete("/sessions/{session_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_session(
    session_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """删除会话"""
    service = ResumeGeneratorService(db)
    session = service.get_session(session_id)

    if not session:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="会话不存在")
    _ensure_session_access(session, current_user)

    db.delete(session)
    db.commit()

    return None


@router.post("/sessions/{session_id}/reset")
async def reset_session(
    session_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """重置会话状态（重新开始）"""
    service = ResumeGeneratorService(db)
    session = service.get_session(session_id)

    if not session:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="会话不存在")
    _ensure_session_access(session, current_user)

    # 重置状态
    session.status = GenerationState.INIT
    session.conversation_history = "[]"
    session.collected_data = "{}"
    setattr(session, "generated_resume", None)
    setattr(session, "final_resume_id", None)

    db.commit()

    return {
        "message": "会话已重置",
        "session_id": session_id,
        "status": GenerationState.INIT.value,
    }
