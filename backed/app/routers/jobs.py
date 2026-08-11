# Job Description Router
# 职位描述（JD）管理路由

from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.job_description import JobDescription
from app.models.match_result import (
    MatchResult,
    normalize_suggestions_payload,
    get_key_suggestions,
)
from app.models.resume import Resume
from app.models.user import User
from app.routers.auth import get_current_user
from app.schemas.resume import ResumeStatus
from app.schemas.job_description import (
    JobDescriptionCreate,
    JobDescriptionUpdate,
    JobDescriptionResponse,
    JobDescriptionListResponse,
    JobMatchRequest,
    JobMatchBatchRequest,
    MatchResultResponse,
    MatchResultListResponse,
    MatchResultSummary,
    MatchComparisonResponse,
    JobDeleteResponse,
    SkillMatchDetail,
    ExperienceMatchDetail,
    EducationMatchDetail,
    MatchSuggestions,
)
from app.services.job_match_service import get_job_match_service, JobMatchService

router = APIRouter(prefix="/jobs", tags=["职位匹配"])


# ============== Helper Functions ==============


def check_job_ownership(job: JobDescription, user_id: int):
    """Check if job belongs to user."""
    if job.user_id != user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="无权访问该职位信息"
        )


def check_resume_ownership(resume: Resume, user_id: int):
    """Check if resume belongs to user."""
    if resume.user_id != user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="无权访问该简历"
        )


def get_user_id(user: User) -> int:
    user_id = user.id
    if isinstance(user_id, int):
        return user_id
    raise HTTPException(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="用户ID无效"
    )


def build_match_suggestions(suggestions) -> MatchSuggestions:
    normalized = normalize_suggestions_payload(suggestions)
    return MatchSuggestions(
        skill_suggestions=normalized.get("skill_suggestions", []),
        experience_suggestions=normalized.get("experience_suggestions", []),
        education_suggestions=normalized.get("education_suggestions", []),
        overall_suggestions=normalized.get("overall_suggestions", []),
    )


def build_match_result_response(result: MatchResult) -> MatchResultResponse:
    """Build MatchResultResponse from MatchResult model."""
    return MatchResultResponse(
        id=result.id,
        job_id=result.job_id,
        resume_id=result.resume_id,
        match_score=result.match_score,
        skills_score=result.skills_score,
        experience_score=result.experience_score,
        education_score=result.education_score,
        overall_score=result.overall_score,
        skill_match=SkillMatchDetail(
            matched_required=result.matched_required_skills,
            matched_preferred=result.matched_preferred_skills or [],
            missing_required=result.missing_required_skills,
            missing_preferred=result.missing_preferred_skills or [],
        ),
        experience_match=ExperienceMatchDetail(
            candidate_years=result.candidate_experience_years or 0,
            required_min=result.job_description.experience_years_min
            if result.job_description
            else None,
            required_max=result.job_description.experience_years_max
            if result.job_description
            else None,
            match_status=result.experience_match_status or "unknown",
        ),
        education_match=EducationMatchDetail(
            candidate_level=result.candidate_education_level or "unknown",
            required_level=result.job_description.education_level
            if result.job_description
            else None,
            match_status=result.education_match_status or "unknown",
        ),
        suggestions=build_match_suggestions(result.suggestions),
        analysis_details=result.analysis_details,
        created_at=result.created_at,
    )


# ============== Job Description CRUD ==============


@router.post(
    "", response_model=JobDescriptionResponse, status_code=status.HTTP_201_CREATED
)
async def create_job(
    job_in: JobDescriptionCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Create a new job description."""
    current_user_id = get_user_id(current_user)
    job = JobDescription(
        title=job_in.title,
        company=job_in.company,
        category=job_in.category,
        required_skills=job_in.required_skills or [],
        preferred_skills=job_in.preferred_skills,
        experience_years_min=job_in.experience_years_min,
        experience_years_max=job_in.experience_years_max,
        education_level=job_in.education_level,
        education_major=job_in.education_major,
        salary_min=job_in.salary_min,
        salary_max=job_in.salary_max,
        salary_currency=job_in.salary_currency,
        location=job_in.location,
        remote_allowed=job_in.remote_allowed,
        description=job_in.description,
        user_id=current_user_id,
    )

    db.add(job)
    db.commit()
    db.refresh(job)

    return job


@router.get("", response_model=JobDescriptionListResponse)
async def list_jobs(
    page: int = Query(1, ge=1, description="页码"),
    page_size: int = Query(20, ge=1, le=100, description="每页数量"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List all job descriptions for current user."""
    current_user_id = get_user_id(current_user)
    offset = (page - 1) * page_size

    query = db.query(JobDescription).filter(JobDescription.user_id == current_user_id)
    total = query.count()
    jobs = query.offset(offset).limit(page_size).all()

    return JobDescriptionListResponse(
        items=[JobDescriptionResponse.model_validate(j) for j in jobs],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/all", response_model=JobDescriptionListResponse)
async def list_all_jobs(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List all job descriptions (for admin or public jobs)."""
    offset = (page - 1) * page_size

    # For now, return all jobs; in production, may filter by visibility
    total = db.query(JobDescription).count()
    jobs = db.query(JobDescription).offset(offset).limit(page_size).all()

    return JobDescriptionListResponse(
        items=[JobDescriptionResponse.model_validate(j) for j in jobs],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/{job_id}", response_model=JobDescriptionResponse)
async def get_job(
    job_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get a specific job description."""
    current_user_id = get_user_id(current_user)
    job = db.query(JobDescription).filter(JobDescription.id == job_id).first()

    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="职位不存在")

    check_job_ownership(job, current_user_id)

    return job


@router.put("/{job_id}", response_model=JobDescriptionResponse)
async def update_job(
    job_id: int,
    job_in: JobDescriptionUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Update a job description."""
    current_user_id = get_user_id(current_user)
    job = db.query(JobDescription).filter(JobDescription.id == job_id).first()

    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="职位不存在")

    check_job_ownership(job, current_user_id)

    # Update fields
    update_data = job_in.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(job, field, value)

    db.commit()
    db.refresh(job)

    return job


@router.delete("/{job_id}", response_model=JobDeleteResponse)
async def delete_job(
    job_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Delete a job description."""
    current_user_id = get_user_id(current_user)
    job = db.query(JobDescription).filter(JobDescription.id == job_id).first()

    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="职位不存在")

    check_job_ownership(job, current_user_id)

    db.delete(job)
    db.commit()

    return JobDeleteResponse(id=job_id, message="职位已删除")


# ============== Job Matching Endpoints ==============


@router.post("/{job_id}/match", response_model=MatchResultResponse)
async def match_job_with_resume(
    job_id: int,
    match_req: JobMatchRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    match_service: JobMatchService = Depends(get_job_match_service),
):
    """
    Match a specific job with a resume.

    Returns detailed match results including:
    - Overall match score
    - Skill matching details
    - Experience matching details
    - Education matching details
    - Polishing suggestions
    """
    current_user_id = get_user_id(current_user)
    # Get job
    job = db.query(JobDescription).filter(JobDescription.id == job_id).first()
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="职位不存在")

    # Get resume
    resume = db.query(Resume).filter(Resume.id == match_req.resume_id).first()
    if not resume:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="简历不存在")

    # Check ownership
    check_resume_ownership(resume, current_user_id)

    if resume.status != ResumeStatus.READY:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="简历尚未就绪，请等待简历处理完成后再进行匹配",
        )

    # Perform matching
    try:
        result = match_service.create_match_result(job, resume)

        # Check if a match result already exists
        existing = (
            db.query(MatchResult)
            .filter(
                MatchResult.job_id == job_id,
                MatchResult.resume_id == match_req.resume_id,
            )
            .first()
        )

        if existing:
            # Update existing result
            existing.match_score = result.match_score
            existing.skills_score = result.skills_score
            existing.experience_score = result.experience_score
            existing.education_score = result.education_score
            existing.overall_score = result.overall_score
            existing.matched_required_skills = result.matched_required_skills
            existing.matched_preferred_skills = result.matched_preferred_skills
            existing.missing_required_skills = result.missing_required_skills
            existing.missing_preferred_skills = result.missing_preferred_skills
            existing.candidate_experience_years = result.candidate_experience_years
            existing.experience_match_status = result.experience_match_status
            existing.candidate_education_level = result.candidate_education_level
            existing.education_match_status = result.education_match_status
            existing.suggestions = result.suggestions
            existing.analysis_details = result.analysis_details
            db.commit()
            db.refresh(existing)
            result = existing
        else:
            # Save new result
            db.add(result)
            db.commit()
            db.refresh(result)

        return build_match_result_response(result)

    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"匹配计算失败: {str(e)}",
        )


@router.get("/{job_id}/matches", response_model=MatchResultListResponse)
async def get_job_matches(
    job_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get all match results for a specific job."""
    current_user_id = get_user_id(current_user)
    job = db.query(JobDescription).filter(JobDescription.id == job_id).first()
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="职位不存在")

    check_job_ownership(job, current_user_id)

    results = db.query(MatchResult).filter(MatchResult.job_id == job_id).all()

    items = []
    for result in results:
        summary = MatchResultSummary(
            id=result.id,
            job_id=result.job_id,
            job_title=job.title,
            company=job.company,
            match_score=round(result.match_score, 1),
            matched_skills_count=len(result.matched_required_skills)
            + len(result.matched_preferred_skills or []),
            missing_skills_count=len(result.missing_required_skills)
            + len(result.missing_preferred_skills or []),
            key_suggestions=get_key_suggestions(result.suggestions),
        )
        items.append(summary)

    # Sort by match score descending
    items.sort(key=lambda x: x.match_score, reverse=True)

    return MatchResultListResponse(
        items=items,
        total=len(items),
        resume_id=0,  # Not applicable for this endpoint
    )


@router.get("/matches/compare/{resume_id}", response_model=MatchComparisonResponse)
async def compare_matches_for_resume(
    resume_id: int,
    limit: int = Query(10, ge=1, le=50, description="返回数量"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Compare match results for all jobs against a resume.

    Returns sorted list by match score for quick comparison.
    """
    current_user_id = get_user_id(current_user)
    resume = db.query(Resume).filter(Resume.id == resume_id).first()
    if not resume:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="简历不存在")

    check_resume_ownership(resume, current_user_id)

    results = (
        db.query(MatchResult)
        .filter(MatchResult.resume_id == resume_id)
        .order_by(MatchResult.match_score.desc())
        .limit(limit)
        .all()
    )

    comparisons = []
    for result in results:
        job = (
            db.query(JobDescription).filter(JobDescription.id == result.job_id).first()
        )
        if job:
            summary = MatchResultSummary(
                id=result.id,
                job_id=result.job_id,
                job_title=job.title,
                company=job.company,
                match_score=round(result.match_score, 1),
                matched_skills_count=len(result.matched_required_skills)
                + len(result.matched_preferred_skills or []),
                missing_skills_count=len(result.missing_required_skills)
                + len(result.missing_preferred_skills or []),
                key_suggestions=get_key_suggestions(result.suggestions),
            )
            comparisons.append(summary)

    return MatchComparisonResponse(
        resume_id=resume_id,
        comparisons=comparisons,
    )


@router.get("/match-result/{match_id}", response_model=MatchResultResponse)
async def get_match_result(
    match_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get detailed match result by ID."""
    current_user_id = get_user_id(current_user)
    result = db.query(MatchResult).filter(MatchResult.id == match_id).first()

    if not result:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="匹配结果不存在"
        )

    # Check ownership (either job or resume owner can view)
    job = db.query(JobDescription).filter(JobDescription.id == result.job_id).first()
    resume = db.query(Resume).filter(Resume.id == result.resume_id).first()

    if job and job.user_id != current_user_id:
        if resume and resume.user_id != current_user_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN, detail="无权访问该匹配结果"
            )

    return build_match_result_response(result)


@router.delete("/match-result/{match_id}")
async def delete_match_result(
    match_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Delete a match result."""
    current_user_id = get_user_id(current_user)
    result = db.query(MatchResult).filter(MatchResult.id == match_id).first()

    if not result:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="匹配结果不存在"
        )

    # Check ownership
    job = db.query(JobDescription).filter(JobDescription.id == result.job_id).first()
    if job and job.user_id != current_user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="无权删除该匹配结果"
        )

    db.delete(result)
    db.commit()

    return {"id": match_id, "message": "匹配结果已删除"}
