import json
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, HTTPException, status

router = APIRouter(prefix="/job-templates", tags=["工作模板"])

_TEMPLATES_DIR = (
    Path(__file__).resolve().parents[2] / "knowledge_base" / "job_templates"
)

_VALID_CATEGORIES = {"technology", "finance", "sales"}


def _load_realistic_templates() -> dict[str, list]:
    realistic_file = _TEMPLATES_DIR / "china_realistic.json"
    if not realistic_file.exists():
        return {}

    try:
        with realistic_file.open("r", encoding="utf-8") as f:
            payload = json.load(f)
    except json.JSONDecodeError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="真实样本模板文件格式无效: china_realistic.json",
        ) from exc

    grouped: dict[str, list] = {}
    for item in payload:
        category = item.get("category")
        if category not in _VALID_CATEGORIES:
            continue
        grouped.setdefault(category, []).append(item)
    return grouped


def _load_templates(category: str) -> list:
    template_file = _TEMPLATES_DIR / f"{category}.json"
    try:
        with template_file.open("r", encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"岗位簇 '{category}' 的模板文件不存在",
        ) from exc
    except json.JSONDecodeError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"模板文件格式无效: {category}.json",
        ) from exc


@router.get("", summary="获取所有工作模板（按类别分组）")
async def get_all_job_templates():
    """返回全部三个岗位簇的工作模板，按 category 分组。"""
    result = {}
    realistic_templates = _load_realistic_templates()
    for cat in sorted(_VALID_CATEGORIES):
        result[cat] = _load_templates(cat) + realistic_templates.get(cat, [])
    return {"templates": result, "total": sum(len(v) for v in result.values())}


@router.get("/{category}", summary="获取指定岗位簇的工作模板列表")
async def get_job_templates_by_category(category: str):
    """
    返回指定岗位簇的工作模板列表。

    - **category**: `technology` | `finance` | `sales`
    """
    if category not in _VALID_CATEGORIES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"无效的岗位簇: '{category}'，有效值为 {sorted(_VALID_CATEGORIES)}",
        )
    templates = _load_templates(category) + _load_realistic_templates().get(category, [])
    return {"category": category, "templates": templates, "total": len(templates)}


@router.get("/{category}/{template_id}", summary="获取单个工作模板详情")
async def get_job_template_by_id(category: str, template_id: str):
    """
    返回指定岗位簇下某个模板的完整数据。

    - **category**: `technology` | `finance` | `sales`
    - **template_id**: 模板 ID，如 `technology-frontend-engineer`
    """
    if category not in _VALID_CATEGORIES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"无效的岗位簇: '{category}'，有效值为 {sorted(_VALID_CATEGORIES)}",
        )
    templates = _load_templates(category) + _load_realistic_templates().get(category, [])
    for t in templates:
        if t.get("id") == template_id:
            return t
    raise HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail=f"模板 '{template_id}' 在岗位簇 '{category}' 中不存在",
    )
