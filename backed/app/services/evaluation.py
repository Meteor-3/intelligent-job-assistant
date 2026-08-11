import json
from dataclasses import dataclass
from typing import Any, Dict, Optional, Protocol

from app.core.constants import SCORE_THRESHOLDS
from app.services.ai_client import AIClient
from app.services.follow_up_strategy import FollowUpResult, validate_follow_up_payload
from app.services.prompts.evaluation_prompt import build_evaluation_prompt


def normalize_follow_up_gap(value: Any) -> Optional[str]:
    if not isinstance(value, str):
        return None

    normalized = value.strip()
    return normalized or None
@dataclass
class EvaluationResult:
    score: float
    feedback: str
    breakdown: Optional[Dict[str, float]] = None
    confidence: Optional[str] = None
    source: str = "rule"
    follow_up_gap: Optional[str] = None
    suggested_follow_up: Optional[FollowUpResult] = None


class EvaluationStrategy(Protocol):
    def evaluate(
        self,
        question: Dict[str, Any],
        answer: str,
        context: Optional[Dict[str, Any]] = None,
        job_context: Optional[Dict[str, Any]] = None,
    ) -> EvaluationResult: ...


class RuleEvaluationStrategy:
    def evaluate(
        self,
        question: Dict[str, Any],
        answer: str,
        context: Optional[Dict[str, Any]] = None,
        job_context: Optional[Dict[str, Any]] = None,
    ) -> EvaluationResult:
        final_score = float((context or {}).get("final_score", 0.0))
        empty_answer = bool((context or {}).get("empty_answer", False))
        missing_interview = bool((context or {}).get("missing_interview", False))
        return self.evaluate_rule_result(
            final_score=final_score,
            empty_answer=empty_answer,
            missing_interview=missing_interview,
        )

    def evaluate_rule_result(
        self,
        *,
        final_score: float,
        empty_answer: bool,
        missing_interview: bool,
    ) -> EvaluationResult:
        if missing_interview:
            return EvaluationResult(
                score=0.0,
                feedback="面试不存在，无法评分。",
                confidence="low",
                source="rule",
                follow_up_gap=None,
            )

        if empty_answer:
            return EvaluationResult(
                score=0.0,
                feedback="回答内容为空，建议补充更完整的作答。",
                confidence="low",
                source="rule",
                follow_up_gap=None,
            )

        if final_score >= SCORE_THRESHOLDS["excellent"]:
            feedback = "回答较完整，整体思路清晰。"
        elif final_score >= SCORE_THRESHOLDS["good"]:
            feedback = "回答较完整，仍可补充细节。"
        else:
            feedback = "回答偏简略，可进一步展开。"

        return EvaluationResult(
            score=final_score,
            feedback=feedback,
            confidence="low",
            source="rule",
            follow_up_gap=None,
        )


class AIEvaluationStrategy:
    def __init__(self, ai_client: AIClient, fallback: RuleEvaluationStrategy):
        self.ai_client = ai_client
        self.fallback = fallback

    async def evaluate(
        self,
        question: Dict[str, Any],
        answer: str,
        context: Optional[Dict[str, Any]] = None,
        job_context: Optional[Dict[str, Any]] = None,
    ) -> EvaluationResult:
        prompt = build_evaluation_prompt(question, answer, job_context=job_context)

        try:
            raw_response = await self.ai_client.chat_sync(
                [{"role": "user", "content": prompt}],
                temperature=0.2,
                max_tokens=700,
                response_format={"type": "json_object"},
            )
            if not raw_response or not raw_response.strip():
                raise ValueError("Empty AI response")
            payload = json.loads(raw_response)
            breakdown = payload.get("breakdown") or {}

            suggested_follow_up = None
            suggested = payload.get("suggested_follow_up")
            if isinstance(suggested, dict) and validate_follow_up_payload(suggested):
                suggested_follow_up = FollowUpResult(
                    question=suggested["question"].strip(),
                    intent=suggested["intent"],
                    reason=str(suggested.get("reason", "")).strip(),
                    confidence=suggested["confidence"],
                    source="ai",
                )

            return EvaluationResult(
                score=float(payload.get("score", 0.0)),
                feedback=str(payload.get("feedback", "")),
                breakdown={
                    "relevance": float(breakdown.get("relevance", 0.0)),
                    "completeness": float(breakdown.get("completeness", 0.0)),
                    "accuracy": float(breakdown.get("accuracy", 0.0)),
                },
                confidence="medium",
                source="ai",
                follow_up_gap=None,
                suggested_follow_up=suggested_follow_up,
            )
        except Exception:
            fallback_result = self.fallback.evaluate(
                question,
                answer,
                context,
                job_context=job_context,
            )
            return EvaluationResult(
                score=fallback_result.score,
                feedback=fallback_result.feedback,
                breakdown=fallback_result.breakdown,
                confidence=fallback_result.confidence,
                source="rule_fallback",
                follow_up_gap=None,
                suggested_follow_up=None,
            )
