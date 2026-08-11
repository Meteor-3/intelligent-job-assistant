# Interview Service
# 面试系统业务逻辑

import json
import asyncio
import inspect
import importlib
import random
from typing import List, Optional, Dict, Any
from pathlib import Path
from enum import Enum

from sqlalchemy.orm import Session

from app.core.constants import SCORE_THRESHOLDS
from app.core.datetime_utils import utc_now_naive
from app.models.interview import (
    Interview,
    InterviewMessage,
    InterviewStatus,
    MessageRole,
)
from app.models.job_description import JobDescription
from app.models.match_result import MatchResult
from app.models.user import User
from app.core.config import get_settings
from app.services.ai_client import AIClient
from app.services.bm25_service import get_bm25_service, BM25Service
from app.services.evaluation import (
    AIEvaluationStrategy,
    EvaluationResult,
    RuleEvaluationStrategy,
)
from app.services.follow_up_strategy import (
    AIFollowUpStrategy,
    BM25FollowUpStrategy,
    FollowUpResult,
)
from app.services.hint_strategy import generate_hint, HintResult
from app.core.logger import setup_logger


FollowUpDecision = importlib.import_module(
    "app.services.follow_up_decision"
).FollowUpDecision
FollowUpDecisionResult = importlib.import_module(
    "app.services.follow_up_decision"
).FollowUpDecisionResult
TemplateFollowUpStrategy = importlib.import_module(
    "app.services.follow_up_templates"
).TemplateFollowUpStrategy


QUESTION_BANK_DIR = Path(__file__).resolve().parents[2] / "knowledge_base"
DEFAULT_JOB_CATEGORY = "technology"
SUPPORTED_JOB_CATEGORIES = {"technology", "finance", "sales"}
LEGACY_JOB_CATEGORY_ALIASES = {
    "technical": "technology",
}
LEGACY_CATEGORY_ALIASES = {
    "technology": {
        "technical": [
            "Python",
            "Web开发",
            "数据库",
            "操作系统",
            "计算机网络",
            "工具",
            "前端",
            "编程基础",
        ],
        "algorithm": ["算法"],
        "system_design": ["系统设计"],
        "project": [],
        "behavioral": [],
    },
    "finance": {},
    "sales": {},
}

logger = setup_logger(__name__)


class InterviewPhase(str, Enum):
    WARM_UP = "warm_up"
    CORE = "core"
    DEEP_DIVE = "deep_dive"


class InterviewService:
    """面试服务类"""

    def __init__(self, db: Session):
        self.db = db
        self.settings = get_settings()
        self.ai_client = AIClient(self.settings)
        self.bm25_service = get_bm25_service()

    def _normalize_job_category(self, job_category: Optional[str]) -> Optional[str]:
        if not job_category:
            return None

        normalized = LEGACY_JOB_CATEGORY_ALIASES.get(job_category, job_category)
        if normalized in SUPPORTED_JOB_CATEGORIES:
            return normalized

        return None

    def get_current_phase(self, interview: Interview) -> str:
        question_count = max(interview.question_count or 0, 1)
        progress = interview.current_question_idx / question_count

        if progress < 1 / 3:
            return InterviewPhase.WARM_UP.value
        if progress < 2 / 3:
            return InterviewPhase.CORE.value
        return InterviewPhase.DEEP_DIVE.value

    def serialize_session_state(
        self, interview: Interview, messages: List[InterviewMessage]
    ) -> Dict[str, Any]:
        return {
            "interview": interview.to_dict(),
            "messages": [m.to_dict() for m in messages],
            "current_question_idx": interview.current_question_idx,
            "current_question": self._build_current_question_from_messages(messages),
            "current_phase": self.get_current_phase(interview),
        }

    def _build_current_question_from_messages(
        self, messages: List[InterviewMessage]
    ) -> Optional[Dict[str, Any]]:
        last_interviewer = next(
            (
                message
                for message in reversed(messages)
                if message.role == MessageRole.INTERVIEWER.value
                and message.question_id is not None
            ),
            None,
        )
        if last_interviewer is None:
            return None

        return {
            "id": last_interviewer.question_id,
            "question": last_interviewer.content,
            "category": last_interviewer.question_category,
            "parent_question_id": last_interviewer.parent_question_id,
            "is_follow_up": last_interviewer.is_follow_up,
            "question_source": last_interviewer.question_source,
        }

    def _get_effective_job_category(self, interview: Interview) -> str:
        if interview.job_id:
            job = (
                self.db.query(JobDescription)
                .filter(JobDescription.id == interview.job_id)
                .first()
            )
            job_category = self._normalize_job_category(job.category) if job else None
            if job_category:
                return job_category

        interview_job_category = self._normalize_job_category(interview.job_category)
        if interview_job_category:
            return interview_job_category

        user = self.db.query(User).filter(User.id == interview.user_id).first()
        user_category = getattr(user, "category", None)
        user_job_category = self._normalize_job_category(
            str(user_category) if user_category else None
        )
        if user_job_category:
            return user_job_category

        return DEFAULT_JOB_CATEGORY

    def _get_question_bank_path(self, job_category: str) -> Path:
        normalized_job_category = (
            self._normalize_job_category(job_category) or DEFAULT_JOB_CATEGORY
        )
        return QUESTION_BANK_DIR / f"questions_{normalized_job_category}.json"

    def _ensure_question_bank_loaded(self, job_category: str) -> None:
        bank_path = self._get_question_bank_path(job_category)
        current_path = (
            Path(self.bm25_service.data_path).resolve()
            if self.bm25_service.data_path
            else None
        )

        if (not self.bm25_service._loaded) or current_path != bank_path.resolve():
            self.bm25_service.load_data(str(bank_path))

    def _normalize_question_categories(
        self,
        categories: Optional[List[str]],
        job_category: str,
        available_categories: List[str],
    ) -> Optional[List[str]]:
        if not categories:
            return None

        available_category_set = set(available_categories)
        alias_mapping = LEGACY_CATEGORY_ALIASES.get(job_category, {})
        normalized_categories: List[str] = []

        for category in categories:
            if category in available_category_set:
                normalized_categories.append(category)
                continue

            alias_targets = alias_mapping.get(category, [])
            normalized_categories.extend(
                target for target in alias_targets if target in available_category_set
            )

        deduplicated_categories = list(dict.fromkeys(normalized_categories))
        return deduplicated_categories or None

    def evaluate_answer(
        self,
        interview_id: int,
        content: str,
        question_id: Optional[int] = None,
        parent_question_id: Optional[int] = None,
    ) -> EvaluationResult:
        strategy = RuleEvaluationStrategy()
        interview = self.get_interview(interview_id)
        if not interview:
            return strategy.evaluate_rule_result(
                final_score=0.0,
                empty_answer=False,
                missing_interview=True,
            )

        text = (content or "").strip()
        if not text:
            return strategy.evaluate_rule_result(
                final_score=0.0,
                empty_answer=True,
                missing_interview=False,
            )

        score = 60.0
        length = len(text)
        if length >= 20:
            score += 10
        if length >= 50:
            score += 10
        if length >= 100:
            score += 5

        effective_job_category = self._get_effective_job_category(interview)
        question: Dict[str, Any] = {}
        effective_question_id = question_id if question_id is not None else parent_question_id
        if effective_question_id is not None:
            self._ensure_question_bank_loaded(effective_job_category)
            _, question = self._build_question_context(
                interview_id=interview_id,
                question_id=question_id,
                parent_question_id=parent_question_id,
            )
            tags = question.get("tags", []) if question else []
            lowered_text = text.lower()
            if any(str(tag).lower() in lowered_text for tag in tags):
                score += 5

        final_score = round(min(100.0, max(0.0, score)), 1)

        return strategy.evaluate(
            question=question,
            answer=text,
            context={
                "final_score": final_score,
                "empty_answer": False,
                "missing_interview": False,
            },
        )

    def _get_async_evaluation_strategy(self):
        if self.settings.DEEPSEEK_API_KEY or self.settings.FALLBACK_API_KEY:
            return AIEvaluationStrategy(self.ai_client, RuleEvaluationStrategy())
        return RuleEvaluationStrategy()

    async def evaluate_answer_async(
        self,
        interview_id: int,
        content: str,
        question_id: Optional[int] = None,
        parent_question_id: Optional[int] = None,
    ) -> EvaluationResult:
        interview = self.get_interview(interview_id)
        strategy = self._get_async_evaluation_strategy()

        if not interview:
            return RuleEvaluationStrategy().evaluate_rule_result(
                final_score=0.0,
                empty_answer=False,
                missing_interview=True,
            )

        text = (content or "").strip()
        if not text:
            return RuleEvaluationStrategy().evaluate_rule_result(
                final_score=0.0,
                empty_answer=True,
                missing_interview=False,
            )

        score = 60.0
        length = len(text)
        if length >= 20:
            score += 10
        if length >= 50:
            score += 10
        if length >= 100:
            score += 5

        effective_job_category = self._get_effective_job_category(interview)
        question: Dict[str, Any] = {}
        effective_question_id = question_id if question_id is not None else parent_question_id
        if effective_question_id is not None:
            self._ensure_question_bank_loaded(effective_job_category)
            _, question = self._build_question_context(
                interview_id=interview_id,
                question_id=question_id,
                parent_question_id=parent_question_id,
            )
            tags = question.get("tags", [])
            lowered_text = text.lower()
            if any(str(tag).lower() in lowered_text for tag in tags):
                score += 5

        final_score = round(min(100.0, max(0.0, score)), 1)
        context = {
            "final_score": final_score,
            "empty_answer": False,
            "missing_interview": False,
        }
        job_context = self._get_job_context(interview)

        if isinstance(strategy, AIEvaluationStrategy):
            return await strategy.evaluate(
                question=question,
                answer=text,
                context=context,
                job_context=job_context,
            )

        evaluate_signature = inspect.signature(strategy.evaluate)
        accepts_job_context = "job_context" in evaluate_signature.parameters or any(
            parameter.kind == inspect.Parameter.VAR_KEYWORD
            for parameter in evaluate_signature.parameters.values()
        )
        if accepts_job_context:
            maybe_result = strategy.evaluate(
                question,
                text,
                context,
                job_context=job_context,
            )
        else:
            maybe_result = strategy.evaluate(question, text, context)
        if inspect.isawaitable(maybe_result):
            return await maybe_result

        return maybe_result

    @staticmethod
    def _build_synthetic_follow_up_question_id(message_id: int) -> int:
        return -int(message_id)

    def _build_question_context(
        self,
        *,
        interview_id: int,
        question_id: Optional[int],
        parent_question_id: Optional[int],
    ) -> tuple[Optional[int], Dict[str, Any]]:
        effective_question_id = question_id if question_id is not None else parent_question_id
        if effective_question_id is None:
            return None, {}

        question: Optional[Dict[str, Any]] = None
        if effective_question_id > 0:
            question = self.bm25_service.get_question_by_id(effective_question_id)

        if question:
            return effective_question_id, question

        interviewer_message = (
            self.db.query(InterviewMessage)
            .filter(InterviewMessage.interview_id == interview_id)
            .filter(InterviewMessage.role == MessageRole.INTERVIEWER.value)
            .filter(InterviewMessage.question_id == effective_question_id)
            .order_by(InterviewMessage.created_at.desc())
            .first()
        )

        if interviewer_message:
            return effective_question_id, {
                "id": effective_question_id,
                "question": interviewer_message.content,
                "category": interviewer_message.question_category,
            }

        return effective_question_id, {"id": effective_question_id}

    def create_interview(
        self,
        user_id: int,
        resume_id: Optional[int] = None,
        job_id: Optional[int] = None,
        match_id: Optional[int] = None,
        question_count: int = 10,
        categories: Optional[List[str]] = None,
        job_category: Optional[str] = None,
    ) -> Interview:
        match_result: Optional[MatchResult] = None

        if match_id is not None:
            match_result = (
                self.db.query(MatchResult).filter(MatchResult.id == match_id).first()
            )
            if not match_result:
                raise ValueError("match_id 不存在")

            if job_id is None:
                job_id = match_result.job_id
            elif job_id != match_result.job_id:
                raise ValueError("job_id 与匹配结果不一致")

            if resume_id is None:
                resume_id = match_result.resume_id
            elif resume_id != match_result.resume_id:
                raise ValueError("resume_id 与匹配结果不一致")

        job: Optional[JobDescription] = None
        if job_id is not None:
            job = self.db.query(JobDescription).filter(JobDescription.id == job_id).first()
            if not job:
                raise LookupError("job_id 不存在")
            if job.user_id != user_id:
                raise PermissionError("无权使用此 JD")

        if match_result is not None:
            owner_job = match_result.job_description
            if owner_job is None:
                raise LookupError("match_id 关联的 JD 不存在")
            if owner_job.user_id != user_id:
                raise PermissionError("无权使用此匹配结果")

        interview = Interview(
            user_id=user_id,
            resume_id=resume_id,
            job_id=job_id,
            match_id=match_id,
            status=InterviewStatus.PENDING.value,
            question_count=question_count,
            categories=categories,
            job_category=job_category,
        )
        self.db.add(interview)
        self.db.commit()
        self.db.refresh(interview)
        return interview

    def get_interview(self, interview_id: int) -> Optional[Interview]:
        """获取面试会话"""
        return self.db.query(Interview).filter(Interview.id == interview_id).first()

    def get_user_interviews(self, user_id: int, limit: int = 20) -> List[Interview]:
        """获取用户的面试列表"""
        return (
            self.db.query(Interview)
            .filter(Interview.user_id == user_id)
            .order_by(Interview.created_at.desc())
            .limit(limit)
            .all()
        )

    def start_interview(self, interview_id: int) -> Optional[Interview]:
        """
        开始面试

        Returns:
            更新后的Interview对象
        """
        interview = self.get_interview(interview_id)
        if not interview:
            return None

        if interview.status != InterviewStatus.PENDING.value:
            return None

        interview.status = InterviewStatus.IN_PROGRESS.value
        interview.started_at = utc_now_naive()
        interview.current_question_idx = 0
        self.db.commit()
        self.db.refresh(interview)

        return interview

    def get_next_question(
        self, interview_id: int, categories: Optional[List[str]] = None
    ) -> Optional[Dict[str, Any]]:
        """
        获取下一道面试题

        Args:
            interview_id: 面试ID
            categories: 分类筛选（可选）

        Returns:
            题目字典或None
        """
        interview = self.get_interview(interview_id)
        if not interview:
            return None

        effective_job_category = self._get_effective_job_category(interview)
        self._ensure_question_bank_loaded(effective_job_category)

        all_questions = self.bm25_service.questions
        question_categories = [
            str(question["category"])
            for question in all_questions
            if isinstance(question.get("category"), str)
        ]
        target_categories = self._normalize_question_categories(
            categories or interview.categories,
            effective_job_category,
            question_categories,
        )

        # 按分类筛选
        if target_categories:
            filtered = [
                q for q in all_questions if q.get("category") in target_categories
            ]
        else:
            filtered = all_questions

        # 获取已问过的题目ID
        asked_ids = set()
        messages = (
            self.db.query(InterviewMessage)
            .filter(InterviewMessage.interview_id == interview_id)
            .filter(InterviewMessage.role == MessageRole.INTERVIEWER.value)
            .filter(InterviewMessage.question_id.isnot(None))
            .all()
        )
        asked_ids = {m.question_id for m in messages}

        # 过滤掉已问过的题目
        available = [q for q in filtered if q["id"] not in asked_ids]

        if not available:
            return None

        should_balance_categories = target_categories is None or len(target_categories) > 1

        if should_balance_categories:
            question = self._select_balanced_question(available, messages, all_questions)
        else:
            # 单分类时保持原有随机行为
            question = random.choice(available)
        return question

    def _select_balanced_question(
        self,
        available_questions: List[Dict[str, Any]],
        asked_messages: List[InterviewMessage],
        all_questions: List[Dict[str, Any]],
    ) -> Dict[str, Any]:
        question_category_by_id = {
            question["id"]: question.get("category")
            for question in all_questions
            if question.get("id") is not None
        }

        category_counts: Dict[str, int] = {}
        for message in asked_messages:
            category = message.question_category or question_category_by_id.get(
                message.question_id
            )
            if not category:
                continue
            category_counts[str(category)] = category_counts.get(str(category), 0) + 1

        available_categories = {
            str(question.get("category") or "uncategorized")
            for question in available_questions
        }
        least_count = min(category_counts.get(category, 0) for category in available_categories)
        least_used_categories = {
            category
            for category in available_categories
            if category_counts.get(category, 0) == least_count
        }

        balanced_pool = [
            question
            for question in available_questions
            if str(question.get("category") or "uncategorized") in least_used_categories
        ]
        return random.choice(balanced_pool or available_questions)

    def _get_job_context(self, interview: Interview) -> Dict[str, Any]:
        job = None
        if interview.job_id:
            job = (
                self.db.query(JobDescription)
                .filter(JobDescription.id == interview.job_id)
                .first()
            )

        return {
            "title": job.title if job else "",
            "category": job.category if job else self._get_effective_job_category(interview),
            "required_skills": (job.required_skills or [])[:3] if job else [],
        }

    def _bm25_fallback(
        self,
        *,
        question: Dict[str, Any],
        answer: str,
        job_context: Dict[str, Any],
        interview_id: int,
        depth: int,
        **_unused_kwargs: Any,
    ) -> Optional[Dict[str, Any]]:
        search_query = f"{question.get('question', '')} {answer}" if question else answer
        results = self.bm25_service.search(search_query, top_k=5)

        asked_ids = {
            m.question_id
            for m in self.db.query(InterviewMessage)
            .filter(InterviewMessage.interview_id == interview_id)
            .filter(InterviewMessage.question_id.isnot(None))
            .all()
        }

        for result in results:
            if result["id"] not in asked_ids:
                return result
        return None

    def _get_follow_up_strategy(self, interview: Interview):
        return AIFollowUpStrategy(
            self.ai_client,
            TemplateFollowUpStrategy(),
            BM25FollowUpStrategy(self._bm25_fallback),
        )

    def _get_follow_up_decision(self) -> Any:
        return FollowUpDecision(max_depth=self.settings.MAX_FOLLOW_UP_DEPTH)

    def should_auto_follow_up(
        self,
        interview_id: int,
        answer: str,
        score: float,
        question_id: Optional[int] = None,
        answer_message_id: Optional[int] = None,
    ) -> Any:
        interview = self.get_interview(interview_id)
        if not interview:
            return FollowUpDecisionResult(False, None, "interview_not_found")

        _answer_message, _resolved_question_id, last_question_msg = self._resolve_follow_up_anchor(
            interview_id=interview_id,
            question_id=question_id,
            answer_message_id=answer_message_id,
        )
        if not last_question_msg:
            return FollowUpDecisionResult(False, None, "anchor_not_found")

        root_question_id = self._get_root_question_id(last_question_msg)
        depth = (
            self._get_follow_up_depth(interview_id, root_question_id)
            if root_question_id is not None
            else 0
        )
        question_count = max(interview.question_count or 0, 1)
        progress = interview.current_question_idx / question_count

        return self._get_follow_up_decision().decide(
            score=score,
            answer_length=len((answer or "").strip()),
            depth=depth,
            interview_progress=progress,
        )

    async def _generate_follow_up_payload(
        self,
        interview_id: int,
        answer: str,
        question_id: Optional[int] = None,
        answer_message_id: Optional[int] = None,
        intent_hint: Optional[str] = None,
        suggested_follow_up: Optional[FollowUpResult] = None,
    ) -> Optional[Dict[str, Any]]:
        interview = self.get_interview(interview_id)
        if not interview:
            return None

        effective_job_category = self._get_effective_job_category(interview)
        self._ensure_question_bank_loaded(effective_job_category)

        answer_message, resolved_question_id, last_question_msg = self._resolve_follow_up_anchor(
            interview_id=interview_id,
            question_id=question_id,
            answer_message_id=answer_message_id,
        )

        if answer_message and answer_message.content:
            answer = answer_message.content

        if not last_question_msg:
            return None

        root_question_id = self._get_root_question_id(last_question_msg)
        if root_question_id is None:
            return None

        if not self._check_follow_up_allowed(interview_id, root_question_id):
            return None

        depth = self._get_follow_up_depth(interview_id, root_question_id) + 1

        resolved_follow_up_question_id, original_question = self._build_question_context(
            interview_id=interview_id,
            question_id=last_question_msg.question_id,
            parent_question_id=root_question_id,
        )
        if resolved_follow_up_question_id is None:
            return None
        strategy = self._get_follow_up_strategy(interview)
        job_context = self._get_job_context(interview)

        result = suggested_follow_up
        if result is not None and intent_hint is not None and result.intent != intent_hint:
            logger.info(
                "Discarding suggested follow-up with mismatched intent: suggested=%s expected=%s",
                result.intent,
                intent_hint,
            )
            result = None

        if result is None:
            try:
                maybe_result = strategy.generate(
                    question=original_question
                    or {"id": resolved_follow_up_question_id, "question": ""},
                    answer=answer,
                    job_context=job_context,
                    interview_id=interview_id,
                    depth=depth,
                    intent_hint=intent_hint,
                    timeout_seconds=self.settings.FOLLOW_UP_TIMEOUT_SECONDS,
                )
                if inspect.isawaitable(maybe_result):
                    result = await maybe_result
                else:
                    result = maybe_result
            except Exception as exc:
                logger.warning("Follow-up strategy failed, fallback to BM25: %s", exc)
                fallback = BM25FollowUpStrategy(self._bm25_fallback)
                result = fallback.generate(
                    question=original_question
                    or {"id": resolved_follow_up_question_id, "question": ""},
                    answer=answer,
                    job_context=job_context,
                    interview_id=interview_id,
                    depth=depth,
                )

        question_payload: Dict[str, Any]
        if result.source == "ai":
            question_payload = {"question": result.question}
        else:
            question_payload = {
                "id": result.question_id,
                "question": result.question,
                "category": result.question_category,
            }

        question_text = str(question_payload.get("question") or "").strip()
        if not question_text:
            logger.warning(
                "Discarding follow-up payload with empty question: source=%s intent=%s",
                result.source,
                result.intent,
            )
            return None

        return {
            "question": question_payload,
            "is_follow_up": True,
            "question_source": result.source,
            "intent": result.intent,
            "reason": result.reason,
            "depth": depth,
            "anchor_question_id": root_question_id,
        }

    async def handle_follow_up_generation(
        self,
        interview_id: int,
        question_id: Optional[int],
        answer_message_id: Optional[int],
        answer_text: str,
        intent_hint: Optional[str],
        suggested_follow_up: Optional[FollowUpResult] = None,
    ) -> Optional[Dict[str, Any]]:
        follow_up = await self._generate_follow_up_payload(
            interview_id=interview_id,
            answer=answer_text,
            question_id=question_id,
            answer_message_id=answer_message_id,
            intent_hint=intent_hint,
            suggested_follow_up=suggested_follow_up,
        )
        if not follow_up:
            return None

        anchor_question_id = follow_up.pop("anchor_question_id", question_id)
        saved_message = self.add_message(
            interview_id=interview_id,
            role=MessageRole.INTERVIEWER.value,
            content=follow_up["question"]["question"],
            question_id=follow_up["question"].get("id"),
            parent_question_id=anchor_question_id,
            question_category=follow_up["question"].get("category")
            if follow_up["question"].get("category")
            else None,
            is_follow_up=True,
            question_source=follow_up["question_source"],
        )

        if saved_message.question_id is None:
            saved_message.question_id = self._build_synthetic_follow_up_question_id(
                saved_message.id
            )
            self.db.commit()
            self.db.refresh(saved_message)

        follow_up["question"]["id"] = saved_message.question_id
        follow_up["question"]["parent_question_id"] = anchor_question_id

        return follow_up

    async def request_hint(
        self,
        interview_id: int,
        question_id: Optional[int] = None,
    ) -> Dict[str, Any]:
        interview = self.get_interview(interview_id)
        if not interview:
            raise ValueError("面试不存在")
        if interview.status != InterviewStatus.IN_PROGRESS.value:
            raise ValueError(f"当前面试状态为 {interview.status}，无法请求提示")

        if question_id is not None:
            _, question = self._build_question_context(
                interview_id=interview_id,
                question_id=question_id,
                parent_question_id=None,
            )
        else:
            messages = self.get_messages(interview_id)
            current = self._build_current_question_from_messages(messages)
            question = current or {}

        question_text = question.get("question", "") if question else ""
        question_category = question.get("category") if question else None
        question_tags = question.get("tags") if question else None

        job_context = self._get_job_context(interview)

        ai_client = AIClient(self.settings)
        hint = await generate_hint(
            ai_client=ai_client,
            question_text=question_text,
            question_category=question_category,
            question_tags=question_tags,
            job_context=job_context,
        )

        msg = self.add_message(
            interview_id=interview_id,
            role=MessageRole.INTERVIEWER.value,
            content=hint.content,
            question_source="hint",
            question_category=question_category,
        )

        return {
            "content": hint.content,
            "source": hint.source,
            "message_id": msg.id,
        }

    def _get_root_question_id(self, last_question_msg: InterviewMessage) -> Optional[int]:
        if not last_question_msg.is_follow_up:
            return last_question_msg.question_id
        return last_question_msg.parent_question_id

    def _get_follow_up_depth(self, interview_id: int, root_question_id: int) -> int:
        return (
            self.db.query(InterviewMessage)
            .filter(InterviewMessage.interview_id == interview_id)
            .filter(InterviewMessage.parent_question_id == root_question_id)
            .filter(InterviewMessage.role == MessageRole.INTERVIEWER.value)
            .filter(InterviewMessage.is_follow_up.is_(True))
            .count()
        )

    def _resolve_follow_up_anchor(
        self,
        *,
        interview_id: int,
        question_id: Optional[int],
        answer_message_id: Optional[int],
    ) -> tuple[Optional[InterviewMessage], Optional[int], Optional[InterviewMessage]]:
        answer_message = None
        if answer_message_id is not None:
            answer_message = (
                self.db.query(InterviewMessage)
                .filter(InterviewMessage.interview_id == interview_id)
                .filter(InterviewMessage.id == answer_message_id)
                .filter(InterviewMessage.role == MessageRole.CANDIDATE.value)
                .first()
            )

        resolved_question_id = question_id
        if answer_message and answer_message.question_id is not None:
            if (
                resolved_question_id is not None
                and resolved_question_id != answer_message.question_id
            ):
                logger.warning(
                    "Follow-up anchor mismatch: payload question_id=%s, answer_message.question_id=%s",
                    resolved_question_id,
                    answer_message.question_id,
                )
                return answer_message, None, None
            resolved_question_id = answer_message.question_id
        elif answer_message and answer_message.parent_question_id is not None:
            if (
                resolved_question_id is not None
                and resolved_question_id != answer_message.parent_question_id
            ):
                logger.warning(
                    "Follow-up anchor mismatch: payload question_id=%s, answer_message.parent_question_id=%s",
                    resolved_question_id,
                    answer_message.parent_question_id,
                )
                return answer_message, None, None
            resolved_question_id = answer_message.parent_question_id

        if resolved_question_id is None:
            return answer_message, None, None

        anchor_question = (
            self.db.query(InterviewMessage)
            .filter(InterviewMessage.interview_id == interview_id)
            .filter(InterviewMessage.role == MessageRole.INTERVIEWER.value)
            .filter(
                (InterviewMessage.question_id == resolved_question_id)
                | (
                    InterviewMessage.is_follow_up.is_(True)
                    & (InterviewMessage.parent_question_id == resolved_question_id)
                )
            )
            .order_by(InterviewMessage.created_at.desc())
            .first()
        )

        return answer_message, resolved_question_id, anchor_question

    def _check_follow_up_allowed(
        self, interview_id: int, root_question_id: Optional[int] = None
    ) -> bool:
        if root_question_id is None:
            last_question = (
                self.db.query(InterviewMessage)
                .filter(InterviewMessage.interview_id == interview_id)
                .filter(InterviewMessage.role == MessageRole.INTERVIEWER.value)
                .order_by(InterviewMessage.created_at.desc())
                .first()
            )
            if not last_question:
                return True
            root_question_id = self._get_root_question_id(last_question)

        if root_question_id is None:
            return True

        depth = self._get_follow_up_depth(interview_id, root_question_id)
        return depth < self.settings.MAX_FOLLOW_UP_DEPTH

    def add_message(
        self,
        interview_id: int,
        role: str,
        content: str,
        question_id: Optional[int] = None,
        parent_question_id: Optional[int] = None,
        question_category: Optional[str] = None,
        is_follow_up: bool = False,
        question_source: Optional[str] = None,
        score: Optional[float] = None,
        feedback: Optional[str] = None,
        evaluation_source: Optional[str] = None,
        evaluation_breakdown: Optional[Dict[str, float]] = None,
        evaluation_confidence: Optional[str] = None,
    ) -> InterviewMessage:
        """
        添加面试消息

        Args:
            interview_id: 面试ID
            role: 角色（candidate/interviewer/system）
            content: 消息内容
            question_id: 关联题目ID
            parent_question_id: 上级问题ID（追问时使用）
            question_category: 题目分类
            is_follow_up: 是否追问
            question_source: 追问来源
            score: 评分
            feedback: 反馈
            evaluation_source: 评估来源
            evaluation_breakdown: 评估细分结果
            evaluation_confidence: 评估置信度

        Returns:
            InterviewMessage对象
        """
        message = InterviewMessage(
            interview_id=interview_id,
            role=role,
            content=content,
            question_id=question_id,
            parent_question_id=parent_question_id,
            question_category=question_category,
            is_follow_up=is_follow_up,
            question_source=question_source,
            score=score,
            feedback=feedback,
            evaluation_source=evaluation_source,
            evaluation_breakdown=json.dumps(evaluation_breakdown, ensure_ascii=False)
            if evaluation_breakdown is not None
            else None,
            evaluation_confidence=evaluation_confidence,
        )
        self.db.add(message)
        self.db.commit()
        self.db.refresh(message)
        return message

    def get_messages(self, interview_id: int) -> List[InterviewMessage]:
        """获取面试消息列表"""
        return (
            self.db.query(InterviewMessage)
            .filter(InterviewMessage.interview_id == interview_id)
            .order_by(InterviewMessage.created_at.asc())
            .all()
        )

    def advance_question(self, interview_id: int) -> Optional[Interview]:
        """
        推进到下一题

        Returns:
            更新后的Interview对象
        """
        interview = self.get_interview(interview_id)
        if not interview:
            return None

        interview.current_question_idx += 1

        # 检查是否完成
        if interview.current_question_idx >= interview.question_count:
            interview.status = InterviewStatus.COMPLETED.value
            interview.completed_at = utc_now_naive()

        self.db.commit()
        self.db.refresh(interview)
        return interview

    def complete_interview(
        self, interview_id: int, score: Optional[float] = None
    ) -> Optional[Interview]:
        """
        完成面试

        Args:
            interview_id: 面试ID
            score: 总分（可选）

        Returns:
            更新后的Interview对象
        """
        interview = self.get_interview(interview_id)
        if not interview:
            return None

        interview.status = InterviewStatus.COMPLETED.value
        interview.completed_at = utc_now_naive()
        if score is not None:
            interview.score = score

        self.db.commit()
        self.db.refresh(interview)
        return interview

    def cancel_interview(self, interview_id: int) -> Optional[Interview]:
        """取消面试"""
        interview = self.get_interview(interview_id)
        if not interview:
            return None

        interview.status = InterviewStatus.CANCELLED.value
        self.db.commit()
        self.db.refresh(interview)
        return interview

    def calculate_score(self, interview_id: int) -> float:
        """
        计算面试总分

        基于所有回答的平均分计算
        """
        messages = (
            self.db.query(InterviewMessage)
            .filter(InterviewMessage.interview_id == interview_id)
            .filter(InterviewMessage.role == MessageRole.CANDIDATE.value)
            .filter(InterviewMessage.score.isnot(None))
            .all()
        )

        if not messages:
            return 0.0

        total_score = sum(m.score for m in messages if m.score is not None)
        return round(total_score / len(messages), 1)

    def restore_session(self, interview_id: int) -> Optional[Dict[str, Any]]:
        """
        恢复面试会话状态

        用于断线重连，返回当前状态和消息历史

        Returns:
            包含interview、messages、current_question_idx的字典
        """
        interview = self.get_interview(interview_id)
        if not interview:
            return None

        messages = self.get_messages(interview_id)
        return self.serialize_session_state(interview, messages)

    def get_interview_statistics(self, interview_id: int) -> Optional[Dict[str, Any]]:
        """
        获取面试统计信息

        Returns:
            统计信息字典
        """
        interview = self.get_interview(interview_id)
        if not interview:
            return None

        messages = self.get_messages(interview_id)

        # 统计回答数量
        answer_count = len(
            [m for m in messages if m.role == MessageRole.CANDIDATE.value]
        )

        # 统计追问数量
        follow_up_count = len([m for m in messages if m.is_follow_up])

        # 计算平均分
        scores = [m.score for m in messages if m.score is not None]
        avg_score = round(sum(scores) / len(scores), 1) if scores else 0

        # 计算面试时长（分钟）
        duration = 0
        if interview.started_at and interview.completed_at:
            duration = int(
                (interview.completed_at - interview.started_at).total_seconds() / 60
            )

        return {
            "answer_count": answer_count,
            "follow_up_count": follow_up_count,
            "total_score": avg_score,
            "average_score": avg_score,
            "duration_minutes": duration,
            "total_questions": interview.question_count,
            "completed": interview.status == InterviewStatus.COMPLETED.value,
        }
