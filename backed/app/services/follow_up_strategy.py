import json
import asyncio
import re
from dataclasses import dataclass
from typing import Any, Callable, Dict, Optional, Protocol

from app.core.logger import setup_logger
from app.services.ai_client import AIClient
from app.services.prompts.follow_up_prompt import build_follow_up_prompt


logger = setup_logger(__name__)


@dataclass
class FollowUpResult:
    question: str
    intent: str
    reason: str
    confidence: str
    source: str
    question_id: Optional[int] = None
    question_category: Optional[str] = None


class TemplateFallbackStrategy(Protocol):
    def generate(
        self,
        intent: str,
        keyword: str | None,
        question_text: str,
    ) -> FollowUpResult: ...


class BM25FollowUpStrategy:
    def __init__(self, generator: Callable[..., Optional[Dict[str, Any]]]):
        self.generator = generator

    def generate(
        self,
        question: Dict[str, Any],
        answer: str,
        job_context: Dict[str, Any],
        **kwargs: Any,
    ) -> FollowUpResult:
        result = self.generator(question=question, answer=answer, job_context=job_context, **kwargs)
        follow_up_question = (result or {}).get("question", "")
        return FollowUpResult(
            question=follow_up_question,
            intent="probe",
            reason="BM25 fallback follow-up",
            confidence="low",
            source="bm25_fallback",
            question_id=(result or {}).get("id"),
            question_category=(result or {}).get("category"),
        )


class AIFollowUpStrategy:
    def __init__(
        self,
        ai_client: AIClient,
        template_fallback: TemplateFallbackStrategy,
        fallback: BM25FollowUpStrategy,
    ):
        self.ai_client = ai_client
        self.template_fallback = template_fallback
        self.fallback = fallback

    def _extract_keyword(self, question: Dict[str, Any], answer: str) -> str | None:
        question_text = str(question.get("question", "") or "")
        cleaned_question = re.sub(r"[^\w\u4e00-\u9fff]+", "", question_text)
        if cleaned_question:
            return cleaned_question[:12]

        cleaned_answer = re.sub(r"[^\w\u4e00-\u9fff]+", "", answer)
        if cleaned_answer:
            return cleaned_answer[:12]
        return None

    def _fallback_to_template(
        self,
        question: Dict[str, Any],
        answer: str,
        job_context: Dict[str, Any],
        intent_hint: str | None,
        **kwargs: Any,
    ) -> FollowUpResult:
        question_text = str(question.get("question", "") or "")
        keyword = self._extract_keyword(question, answer)
        template_intent = intent_hint or "probe"

        try:
            return self.template_fallback.generate(
                intent=template_intent,
                keyword=keyword,
                question_text=question_text,
            )
        except Exception as exc:
            logger.warning("Template fallback failed, fallback to BM25: %s", exc)
            return self.fallback.generate(question, answer, job_context, **kwargs)

    def _validate(self, payload: Dict[str, Any]) -> bool:
        return validate_follow_up_payload(payload)

    async def generate(
        self,
        question: Dict[str, Any],
        answer: str,
        job_context: Dict[str, Any],
        intent_hint: str | None = None,
        **kwargs: Any,
    ) -> FollowUpResult:
        timeout_seconds = kwargs.get("timeout_seconds")

        try:
            chat_coro = self.ai_client.chat_sync(
                [
                    {
                        "role": "user",
                        "content": build_follow_up_prompt(
                            question,
                            answer,
                            job_context,
                            intent_hint=intent_hint,
                        ),
                    }
                ],
                temperature=0.2,
                max_tokens=400,
                response_format={"type": "json_object"},
            )

            if timeout_seconds is not None:
                raw = await asyncio.wait_for(chat_coro, timeout=timeout_seconds)
            else:
                raw = await chat_coro
        except Exception as exc:
            logger.warning(
                "AI chat_sync failed, fallback to template | exc_type=%s | exc_repr=%r | timeout_seconds=%s",
                type(exc).__name__,
                exc,
                timeout_seconds,
                exc_info=True,
            )
            return self._fallback_to_template(
                question,
                answer,
                job_context,
                intent_hint,
                **kwargs,
            )

        if raw.startswith("【错误】"):
            logger.warning("AI returned error string for follow-up: %s", raw)
            return self._fallback_to_template(
                question,
                answer,
                job_context,
                intent_hint,
                **kwargs,
            )

        try:
            payload = json.loads(raw)
        except json.JSONDecodeError:
            logger.warning("AI returned non-JSON follow-up response")
            return self._fallback_to_template(
                question,
                answer,
                job_context,
                intent_hint,
                **kwargs,
            )

        if not self._validate(payload):
            logger.warning("AI returned invalid follow-up payload")
            return self._fallback_to_template(
                question,
                answer,
                job_context,
                intent_hint,
                **kwargs,
            )

        logger.info(
            "AI follow-up generated",
            extra={
                "source": "ai",
                "intent": payload["intent"],
                "question_length": len(payload["question"]),
            },
        )

        return FollowUpResult(
            question=payload["question"].strip(),
            intent=payload["intent"],
            reason=str(payload.get("reason", "")).strip(),
            confidence=payload["confidence"],
            source="ai",
        )


def validate_follow_up_payload(payload: Dict[str, Any]) -> bool:
    """校验追问 payload 是否合法。

    此函数同时被评估解析（AIEvaluationStrategy）和追问生成（AIFollowUpStrategy）使用，
    修改时需保证两端一致。
    """
    intent = payload.get("intent")
    question = payload.get("question")
    confidence = payload.get("confidence")
    if intent not in {"probe", "clarify", "challenge"}:
        return False
    if not isinstance(question, str) or not question.strip():
        return False
    if confidence not in {"high", "medium", "low"}:
        return False
    return True
