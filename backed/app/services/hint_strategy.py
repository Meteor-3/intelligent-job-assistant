import asyncio
from dataclasses import dataclass
from typing import Any, Dict, Optional, Sequence

from app.core.logger import setup_logger
from app.services.prompts.hint_prompt import build_hint_prompt


logger = setup_logger(__name__)

AI_HINT_TIMEOUT_SECONDS = 15
GENERIC_HINT = "请从以下角度思考：1. 问题的核心要求是什么？2. 你有哪些相关经验？3. 可以分步骤解决吗？"

CATEGORY_HINT_TEMPLATES = {
    "technology": "技术类题目可先抓核心概念，再结合项目场景说明实现步骤，最后补充取舍、优化或踩坑经验。",
    "finance": "金融类题目可先判断业务目标和风险点，再结合数据、流程或合规要求，说明你的分析路径。",
    "sales": "销售类题目可先明确客户需求和决策链，再思考沟通策略、异议处理和推进成交的关键动作。",
}


@dataclass
class HintResult:
    content: str
    source: str


def _normalize_category(question_category: Optional[str]) -> str:
    return str(question_category or "").strip().lower()


def _fallback_to_template(question_category: Optional[str]) -> HintResult:
    template = CATEGORY_HINT_TEMPLATES.get(_normalize_category(question_category))
    if template:
        return HintResult(content=template, source="template")
    return HintResult(content=GENERIC_HINT, source="fallback")


def _is_invalid_ai_content(content: Any) -> bool:
    if not isinstance(content, str):
        return True
    stripped = content.strip()
    return not stripped or stripped.startswith("【错误】")


async def generate_hint(
    ai_client: Any,
    question_text: str,
    question_category: Optional[str] = None,
    question_tags: Optional[Sequence[str]] = None,
    job_context: Optional[Dict[str, Any]] = None,
) -> HintResult:
    prompt = build_hint_prompt(
        question_text=question_text,
        question_category=question_category,
        question_tags=question_tags,
        job_context=job_context,
    )

    try:
        raw_content = await asyncio.wait_for(
            ai_client.chat_sync(
                [{"role": "user", "content": prompt}],
                temperature=0.2,
                max_tokens=180,
            ),
            timeout=AI_HINT_TIMEOUT_SECONDS,
        )
    except Exception as exc:
        logger.warning(
            "AI hint generation failed, fallback to template | exc_type=%s | exc_repr=%r | timeout_seconds=%s",
            type(exc).__name__,
            exc,
            AI_HINT_TIMEOUT_SECONDS,
            exc_info=True,
        )
        return _fallback_to_template(question_category)

    if _is_invalid_ai_content(raw_content):
        logger.warning("AI returned invalid hint content, fallback to template")
        return _fallback_to_template(question_category)

    return HintResult(content=raw_content.strip(), source="ai")
