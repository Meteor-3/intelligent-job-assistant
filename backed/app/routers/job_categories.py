import json
from pathlib import Path

from fastapi import APIRouter, HTTPException, status

from app.schemas.job_category import JobCategoryListResponse, JobCategoryMetadata


router = APIRouter(prefix="/job-categories", tags=["岗位簇"])

_CATEGORIES_FILE = (
    Path(__file__).resolve().parents[2] / "knowledge_base" / "categories.json"
)


@router.get("", response_model=JobCategoryListResponse)
async def get_job_categories():
    try:
        with _CATEGORIES_FILE.open("r", encoding="utf-8") as file:
            payload = json.load(file)
    except FileNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="岗位簇元数据文件不存在",
        ) from exc
    except json.JSONDecodeError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="岗位簇元数据文件格式无效",
        ) from exc

    categories = payload.get("categories")
    if not isinstance(categories, list):
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="岗位簇元数据格式无效",
        )

    return JobCategoryListResponse(
        categories=[JobCategoryMetadata.model_validate(item) for item in categories]
    )
