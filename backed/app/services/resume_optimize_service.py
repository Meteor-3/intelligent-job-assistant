import asyncio
import json
import re
from typing import Any, Dict

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.core.logger import setup_logger
from app.models.job_description import JobDescription
from app.models.match_result import MatchResult
from app.models.resume import Resume
from app.schemas.resume import ResumeStatus
from app.services.ai_client import AIClient
from app.services.prompts.resume_health_prompt import build_health_check_prompt
from app.services.prompts.resume_targeted_prompt import build_targeted_optimize_prompt


logger = setup_logger(__name__)

AI_HEALTH_CHECK_TIMEOUT_SECONDS = 20
AI_HEALTH_CHECK_MAX_EMPTY_RETRIES = 2
AI_TARGETED_OPTIMIZE_TIMEOUT_SECONDS = 20
AI_TARGETED_OPTIMIZE_MAX_EMPTY_RETRIES = 2

ai_client = AIClient()

_ROOT_KEY_ALIASES = {
    "work_experience": "workExperience",
    "project_experience": "projects",
    "project_experiences": "projects",
}

_TARGET_FIELD_ALIASES = {
    "targetPosition": "position",
    "targetCity": "city",
    "expectedSalary": "salary",
    "availability": "jobType",
}


def _snake_to_camel(value: str) -> str:
    if "_" not in value:
        return value
    head, *tail = value.split("_")
    return head + "".join(part[:1].upper() + part[1:] for part in tail if part)


def _normalize_value(value: Any) -> Any:
    if isinstance(value, dict):
        return {_snake_to_camel(str(key)): _normalize_value(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_normalize_value(item) for item in value]
    return value


def _normalize_resume_data(data: Dict[str, Any]) -> Dict[str, Any]:
    if not isinstance(data, dict):
        return {}

    normalized: Dict[str, Any] = {}
    for raw_key, raw_value in data.items():
        key = _ROOT_KEY_ALIASES.get(str(raw_key), _snake_to_camel(str(raw_key)))
        normalized[key] = _normalize_value(raw_value)

    job_target = normalized.get("jobTarget")
    if isinstance(job_target, dict):
        for source_key, target_key in _TARGET_FIELD_ALIASES.items():
            if source_key in normalized and target_key not in job_target:
                job_target[target_key] = normalized[source_key]
    else:
        job_target = {}
        for source_key, target_key in _TARGET_FIELD_ALIASES.items():
            if source_key in normalized:
                job_target[target_key] = normalized[source_key]
        if job_target:
            normalized["jobTarget"] = job_target

    return normalized


def _parse_ai_json_response(text: str) -> Dict[str, Any]:
    if not isinstance(text, str) or not text.strip():
        raise ValueError("无法解析 AI 响应")

    stripped = text.strip()
    try:
        parsed = json.loads(stripped)
    except json.JSONDecodeError:
        match = re.search(r"```(?:json)?\s*\n?(.*?)\n?```", stripped, re.DOTALL)
        if not match:
            raise ValueError("无法解析 AI 响应")
        try:
            parsed = json.loads(match.group(1).strip())
        except json.JSONDecodeError as exc:
            raise ValueError("无法解析 AI 响应") from exc

    if not isinstance(parsed, dict):
        raise ValueError("无法解析 AI 响应")
    return parsed


def _select_resume_payload(resume: Resume) -> Dict[str, Any]:
    corrected = (
        resume.corrected_data
        if isinstance(resume.corrected_data, dict) and resume.corrected_data is not None
        else None
    )
    parsed = (
        resume.parsed_data
        if isinstance(resume.parsed_data, dict) and resume.parsed_data is not None
        else None
    )
    raw_data = corrected if corrected is not None else parsed
    return _normalize_resume_data(raw_data if raw_data is not None else {})


async def _request_health_check(messages: list) -> str:
    return await asyncio.wait_for(
        ai_client.chat_sync(
            messages,
            temperature=0.3,
            max_tokens=2000,
            response_format={"type": "json_object"},
        ),
        timeout=AI_HEALTH_CHECK_TIMEOUT_SECONDS,
    )


async def _request_targeted_optimize(messages: list) -> str:
    return await asyncio.wait_for(
        ai_client.chat_sync(
            messages,
            temperature=0.3,
            max_tokens=2500,
            response_format={"type": "json_object"},
        ),
        timeout=AI_TARGETED_OPTIMIZE_TIMEOUT_SECONDS,
    )


async def health_check(resume_id: int, db: Session) -> Dict[str, Any]:
    resume = db.query(Resume).filter(Resume.id == resume_id).first()
    if resume is None:
        raise HTTPException(status_code=404, detail="简历不存在")

    if resume.status != ResumeStatus.READY:
        raise HTTPException(status_code=400, detail="简历尚未准备好，请先编辑保存")

    normalized_data = _select_resume_payload(resume)
    if not normalized_data:
        raise HTTPException(status_code=400, detail="简历无有效数据")

    messages = build_health_check_prompt(normalized_data)

    last_content = ""
    for attempt in range(AI_HEALTH_CHECK_MAX_EMPTY_RETRIES + 1):
        last_content = await _request_health_check(messages)
        if isinstance(last_content, str) and last_content.strip():
            return _parse_ai_json_response(last_content)

        if attempt < AI_HEALTH_CHECK_MAX_EMPTY_RETRIES:
            logger.warning("AI health check returned empty content, retrying | attempt=%s", attempt + 1)
            await asyncio.sleep(1)

    return _parse_ai_json_response(last_content)


async def targeted_optimize(
    resume_id: int,
    job_id: int,
    match_id: int,
    db: Session,
) -> Dict[str, Any]:
    resume = db.query(Resume).filter(Resume.id == resume_id).first()
    if resume is None:
        raise HTTPException(status_code=404, detail="简历不存在")

    if resume.status != ResumeStatus.READY:
        raise HTTPException(status_code=400, detail="简历尚未准备好，请先编辑保存")

    job = db.query(JobDescription).filter(JobDescription.id == job_id).first()
    if job is None:
        raise HTTPException(status_code=404, detail="职位不存在")

    match = db.query(MatchResult).filter(MatchResult.id == match_id).first()
    if match is None:
        raise HTTPException(status_code=404, detail="匹配结果不存在")

    if int(match.resume_id) != int(resume_id) or int(match.job_id) != int(job_id):
        raise HTTPException(status_code=403, detail="匹配结果与简历或岗位不一致")

    normalized_data = _select_resume_payload(resume)
    if not normalized_data:
        raise HTTPException(status_code=400, detail="简历无有效数据")

    job_data = job.to_dict()
    match_data = match.to_dict()
    messages = build_targeted_optimize_prompt(normalized_data, job_data, match_data)

    last_content = ""
    for attempt in range(AI_TARGETED_OPTIMIZE_MAX_EMPTY_RETRIES + 1):
        last_content = await _request_targeted_optimize(messages)
        if isinstance(last_content, str) and last_content.strip():
            return _parse_ai_json_response(last_content)

        if attempt < AI_TARGETED_OPTIMIZE_MAX_EMPTY_RETRIES:
            logger.warning(
                "AI targeted optimize returned empty content, retrying | attempt=%s",
                attempt + 1,
            )
            await asyncio.sleep(1)

    return _parse_ai_json_response(last_content)
