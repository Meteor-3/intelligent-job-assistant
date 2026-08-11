# Resume Router
# 简历路由 - 10个API端点实现

import asyncio
from typing import Optional
from urllib.parse import quote

from fastapi import (
    APIRouter,
    Depends,
    Header,
    HTTPException,
    UploadFile,
    File,
    BackgroundTasks,
    Query,
    status,
)
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.datetime_utils import shanghai_now
from app.core.logger import setup_logger
from app.core.security import decode_access_token
from app.models.resume import Resume
from app.models.user import User
from app.routers.auth import get_current_user
from app.schemas.resume import (
    ResumeResponse,
    ResumeListResponse,
    ResumeUpdate,
    ResumeCorrect,
    ResumeContentResponse,
    ResumeParseResponse,
    ResumeProgressResponse,
    ResumeDeleteResponse,
    ResumeCreateManual,
    ResumeStatus,
)
from app.services import resume_optimize_service
from app.services.resume_service import resume_service, process_resume_background

logger = setup_logger(__name__)

router = APIRouter(prefix="/resumes", tags=["resumes"])


class ResumeTargetedOptimizeRequest(BaseModel):
    job_id: int = Field(..., gt=0, description="岗位ID")
    match_id: int = Field(..., gt=0, description="匹配结果ID")


def _current_user_id(current_user: User) -> int:
    return int(getattr(current_user, "id"))


def _current_user_is_superuser(current_user: User) -> bool:
    return bool(getattr(current_user, "is_superuser", False))


def _ensure_resume_access(resume: Resume, current_user: User) -> None:
    if _current_user_is_superuser(current_user):
        return
    if int(getattr(resume, "user_id")) != _current_user_id(current_user):
        raise HTTPException(status_code=403, detail="无权访问此简历")


def _resolve_stream_user(
    db: Session,
    authorization: Optional[str] = None,
    token: Optional[str] = None,
) -> User:
    raw_token = token

    if authorization:
        scheme, _, credentials = authorization.partition(" ")
        if scheme.lower() == "bearer" and credentials:
            raw_token = credentials

    if not raw_token:
        raise HTTPException(status_code=401, detail="无效的认证凭据")

    payload = decode_access_token(raw_token)
    if payload is None:
        raise HTTPException(status_code=401, detail="无效的认证凭据")

    user_id = payload.get("sub")
    if user_id is None:
        raise HTTPException(status_code=401, detail="无效的认证凭据")

    user = db.query(User).filter(User.id == int(user_id)).first()
    if user is None:
        raise HTTPException(status_code=401, detail="无效的认证凭据")

    return user


# ============== API Endpoints ==============


@router.post(
    "/upload", response_model=ResumeResponse, status_code=status.HTTP_201_CREATED
)
async def upload_resume(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Upload a new resume file.

    - **file**: Resume file (PDF, DOC, DOCX, TXT, or image)
    - **current_user**: Current authenticated user (from JWT token)

    Returns created resume metadata and triggers background processing.
    """
    user_id = _current_user_id(current_user)
    try:
        # Create resume record
        resume = await resume_service.create_resume(db, file, user_id)
        if not resume.file_path or not resume.file_type:
            raise ValueError("简历文件信息不完整")

        # Trigger background processing
        background_tasks.add_task(
            process_resume_background,
            int(getattr(resume, "id")),
            resume.file_path,
            resume.file_type,
        )

        logger.info(f"Resume uploaded: id={resume.id}, file={file.filename}")
        return ResumeResponse.from_orm_with_extra(resume)

    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Upload failed: {e}")
        raise HTTPException(status_code=500, detail=f"上传失败: {str(e)}")


@router.post(
    "/create", response_model=ResumeResponse, status_code=status.HTTP_201_CREATED
)
def create_manual_resume(
    resume_data: ResumeCreateManual,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Create a blank manual resume.

    - **resume_data**: Optional title for the new resume
    """
    user_id = _current_user_id(current_user)

    resume = resume_service.create_manual_resume(db, user_id, resume_data.title)

    logger.info(f"Manual resume created: id={resume.id}, title={resume.title}")
    return ResumeResponse.from_orm_with_extra(resume)


@router.get("", response_model=ResumeListResponse)
def list_resumes(
    user_id: Optional[int] = None,
    skip: int = 0,
    limit: int = 100,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    List all resumes with pagination.

    - **user_id**: Filter by user ID
    - **skip**: Number of records to skip
    - **limit**: Maximum number of records to return
    """
    try:
        if not _current_user_is_superuser(current_user):
            resumes, total = resume_service.get_resumes_by_user(
                db, _current_user_id(current_user), skip, limit
            )
        elif user_id:
            resumes, total = resume_service.get_resumes_by_user(
                db, user_id, skip, limit
            )
        else:
            # Get all resumes (admin view)
            query = db.query(Resume)
            total = query.count()
            resumes = (
                query.order_by(Resume.created_at.desc()).offset(skip).limit(limit).all()
            )

        return ResumeListResponse(
            items=[ResumeResponse.from_orm_with_extra(r) for r in resumes],
            total=total,
            page=skip // limit + 1 if limit > 0 else 1,
            page_size=limit,
        )

    except Exception as e:
        logger.error(f"List resumes failed: {e}")
        raise HTTPException(status_code=500, detail=f"获取列表失败: {str(e)}")


@router.get("/{resume_id}", response_model=ResumeResponse)
def get_resume(
    resume_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Get resume details by ID.

    - **resume_id**: Resume ID
    """
    resume = resume_service.get_resume(db, resume_id)
    if not resume:
        raise HTTPException(status_code=404, detail="简历不存在")
    _ensure_resume_access(resume, current_user)

    return ResumeResponse.from_orm_with_extra(resume)


@router.post("/{resume_id}/health-check")
async def health_check_resume(
    resume_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Run AI health check for a saved resume.

    - **resume_id**: Resume ID
    """
    resume = resume_service.get_resume(db, resume_id)
    if not resume:
        raise HTTPException(status_code=404, detail="简历不存在")
    _ensure_resume_access(resume, current_user)

    result = await resume_optimize_service.health_check(resume_id, db)
    logger.info(f"Resume health check completed: id={resume_id}")
    return result


@router.post("/{resume_id}/targeted-optimize")
async def targeted_optimize_resume(
    resume_id: int,
    optimize_request: ResumeTargetedOptimizeRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Run AI targeted optimization for a saved resume and a specific job match.

    - **resume_id**: Resume ID
    - **job_id**: Job ID from request body
    - **match_id**: Match result ID from request body
    """
    resume = resume_service.get_resume(db, resume_id)
    if not resume:
        raise HTTPException(status_code=404, detail="简历不存在")
    _ensure_resume_access(resume, current_user)

    result = await resume_optimize_service.targeted_optimize(
        resume_id,
        optimize_request.job_id,
        optimize_request.match_id,
        db,
    )
    logger.info(
        "Resume targeted optimize completed: resume_id=%s, job_id=%s, match_id=%s",
        resume_id,
        optimize_request.job_id,
        optimize_request.match_id,
    )
    return result


@router.put("/{resume_id}", response_model=ResumeResponse)
def update_resume(
    resume_id: int,
    resume_update: ResumeUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Update resume information.

    - **resume_id**: Resume ID
    - **resume_update**: Fields to update

    注意：此端点用于更新简历元数据（如文件名、状态等），不用于更新解析数据。
    """
    existing_resume = resume_service.get_resume(db, resume_id)
    if not existing_resume:
        raise HTTPException(status_code=404, detail="简历不存在")
    _ensure_resume_access(existing_resume, current_user)

    resume = resume_service.update_resume(db, resume_id, resume_update)
    if not resume:
        raise HTTPException(status_code=404, detail="简历不存在")

    logger.info(f"Resume updated: id={resume_id}")
    return ResumeResponse.from_orm_with_extra(resume)


@router.delete("/{resume_id}", response_model=ResumeDeleteResponse)
def delete_resume(
    resume_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Delete resume by ID.

    - **resume_id**: Resume ID

    注意：此操作会同时删除数据库记录和上传的文件。
    """
    resume = resume_service.get_resume(db, resume_id)
    if not resume:
        raise HTTPException(status_code=404, detail="简历不存在")
    _ensure_resume_access(resume, current_user)

    success = resume_service.delete_resume(db, resume_id)
    if not success:
        raise HTTPException(status_code=404, detail="简历不存在")

    logger.info(f"Resume deleted: id={resume_id}")
    return ResumeDeleteResponse(id=resume_id, message="简历删除成功")


@router.get("/{resume_id}/content", response_model=ResumeContentResponse)
def get_resume_content(
    resume_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Get raw content (OCR text) of resume.

    - **resume_id**: Resume ID

    Returns the raw text extracted from the resume file.
    """
    resume = resume_service.get_resume(db, resume_id)
    if not resume:
        raise HTTPException(status_code=404, detail="简历不存在")
    _ensure_resume_access(resume, current_user)

    return ResumeContentResponse(
        id=resume.id,
        filename=resume.filename,
        original_filename=resume.original_filename,
        raw_content=resume.raw_content,
        file_type=resume.file_type,
    )


@router.post("/{resume_id}/parse", response_model=ResumeParseResponse)
def parse_resume(
    resume_id: int,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Trigger resume parsing manually.

    - **resume_id**: Resume ID

    重新触发简历解析流程（适用于状态为 error 或需要重新解析的情况）。
    """
    resume = resume_service.get_resume(db, resume_id)
    if not resume:
        raise HTTPException(status_code=404, detail="简历不存在")
    _ensure_resume_access(resume, current_user)
    if not resume.file_path or not resume.file_type:
        raise HTTPException(status_code=400, detail="该简历没有可解析的文件")

    # Update status to processing
    from app.schemas.resume import ResumeUpdate

    resume_service.update_resume(
        db,
        resume_id,
        ResumeUpdate(status="processing", progress=0, progress_message="重新解析..."),
    )

    # Trigger background processing
    background_tasks.add_task(
        process_resume_background, resume_id, resume.file_path, resume.file_type
    )

    logger.info(f"Resume parsing triggered: id={resume_id}")
    return ResumeParseResponse(
        id=resume_id,
        status="processing",
        progress=0,
        progress_message="重新解析...",
        parsed_data=None,
    )


@router.get("/{resume_id}/parse", response_model=ResumeParseResponse)
def get_parse_result(
    resume_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Get resume parsing result.

    - **resume_id**: Resume ID

    Returns current parsing status and parsed data.
    """
    resume = resume_service.get_resume(db, resume_id)
    if not resume:
        raise HTTPException(status_code=404, detail="简历不存在")
    _ensure_resume_access(resume, current_user)

    return ResumeParseResponse(
        id=resume_id,
        status=resume.status,
        progress=resume.progress,
        progress_message=resume.progress_message,
        parsed_data=resume.parsed_data,
        error_message=resume.error_message,
    )


@router.post("/{resume_id}/correct", response_model=ResumeResponse)
def correct_resume(
    resume_id: int,
    correction: ResumeCorrect,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Manually correct parsed resume data.

    - **resume_id**: Resume ID
    - **correction**: Corrected data

    人工校正解析后的简历数据。校正后的数据将存储在 corrected_data 字段中。
    """
    resume = resume_service.get_resume(db, resume_id)
    if not resume:
        raise HTTPException(status_code=404, detail="简历不存在")
    _ensure_resume_access(resume, current_user)

    # Update corrected data
    updated_resume = resume_service.update_corrected_data(
        db, resume_id, correction.corrected_data, correction.title
    )

    if not updated_resume:
        raise HTTPException(status_code=500, detail="校正失败")

    logger.info(f"Resume corrected: id={resume_id}")
    return ResumeResponse.from_orm_with_extra(updated_resume)


@router.get("/{resume_id}/export/pdf")
def export_resume_pdf(
    resume_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Export a resume as a PDF file stream."""
    resume = resume_service.get_resume(db, resume_id)
    if not resume:
        raise HTTPException(status_code=404, detail="简历不存在")
    _ensure_resume_access(resume, current_user)

    pdf_bytes = resume_service.generate_resume_pdf(db, resume_id)
    if not pdf_bytes:
        raise HTTPException(status_code=500, detail="PDF生成失败")

    raw_title = resume.title or resume.original_filename or "我的简历"
    safe_title = "".join(ch for ch in raw_title if ch not in r'\\/:*?"<>|').strip() or "我的简历"
    date_text = shanghai_now().strftime("%Y%m%d")
    filename = f"简历_{safe_title}_{date_text}.pdf"
    encoded_filename = quote(filename)

    return StreamingResponse(
        iter([pdf_bytes]),
        media_type="application/pdf",
        headers={
            "Content-Disposition": f"attachment; filename*=UTF-8''{encoded_filename}",
            "Content-Type": "application/pdf",
        },
    )


@router.get("/{resume_id}/progress")
def get_resume_progress_stream(
    resume_id: int,
    token: Optional[str] = Query(None, description="JWT token for SSE clients"),
    authorization: Optional[str] = Header(None),
    db: Session = Depends(get_db),
):
    """
    Get resume processing progress (Server-Sent Events).

    - **resume_id**: Resume ID

    流式返回简历处理进度，适用于前端实时显示进度条。

    Usage:
        const eventSource = new EventSource(`/api/v1/resumes/${id}/progress`);
        eventSource.onmessage = (event) => {
            const data = JSON.parse(event.data);
            console.log(data.progress, data.progress_message);
        };
    """
    current_user = _resolve_stream_user(db, authorization=authorization, token=token)

    resume = resume_service.get_resume(db, resume_id)
    if not resume:
        raise HTTPException(status_code=404, detail="简历不存在")
    _ensure_resume_access(resume, current_user)

    async def generate_progress():
        """Generate SSE stream for progress updates."""
        import json

        # Use independent session for polling
        poll_db = None
        try:
            from app.core.database import SessionLocal

            poll_db = SessionLocal()

            last_status = None
            max_polls = 300  # Max 5 minutes (1s * 300)
            poll_count = 0

            while poll_count < max_polls:
                poll_count += 1

                poll_db.expire_all()

                # Fetch fresh data
                current_resume = (
                    poll_db.query(Resume)
                    .filter(Resume.id == resume_id)
                    .execution_options(populate_existing=True)
                    .first()
                )
                if not current_resume:
                    break

                # Send update
                data = {
                    "id": current_resume.id,
                    "status": current_resume.status,
                    "progress": current_resume.progress,
                    "progress_message": current_resume.progress_message,
                    "parsed_data": current_resume.parsed_data
                    if current_resume.status == ResumeStatus.READY
                    else None,
                    "error_message": current_resume.error_message,
                }

                yield f"data: {json.dumps(data)}\n\n"

                # Check if processing is complete
                if current_resume.status in [ResumeStatus.READY, ResumeStatus.ERROR, ResumeStatus.FAILED]:
                    break

                # Wait before next poll
                await asyncio.sleep(1)

            # Send final update
            yield f"data: {json.dumps({'done': True})}\n\n"

        finally:
            if poll_db:
                poll_db.close()

    return StreamingResponse(
        generate_progress(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
