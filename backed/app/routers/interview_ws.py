# Interview WebSocket Router
# 面试系统WebSocket路由

import json
from typing import Optional, List
from enum import Enum

from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Query, Depends
from sqlalchemy.orm import Session

from app.core.database import SessionLocal
from app.core.datetime_utils import serialize_utc_datetime, utc_now_naive
from app.core.security import decode_access_token
from app.models.interview import (
    Interview,
    InterviewMessage,
    InterviewStatus,
    MessageRole,
)
from app.services.interview_service import InterviewService


router = APIRouter(tags=["面试WebSocket"])


def get_db():
    """获取数据库会话"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


class ConnectionManager:
    """WebSocket连接管理器"""

    def __init__(self):
        # interview_id -> list of websocket connections
        self.active_connections: dict[int, list[WebSocket]] = {}

    async def connect(self, websocket: WebSocket, interview_id: int):
        """接受连接"""
        await websocket.accept()
        if interview_id not in self.active_connections:
            self.active_connections[interview_id] = []
        self.active_connections[interview_id].append(websocket)

    def disconnect(self, websocket: WebSocket, interview_id: int):
        """断开连接"""
        if interview_id in self.active_connections:
            if websocket in self.active_connections[interview_id]:
                self.active_connections[interview_id].remove(websocket)
            if not self.active_connections[interview_id]:
                del self.active_connections[interview_id]

    async def send_personal_message(self, message: dict, websocket: WebSocket):
        """发送个人消息"""
        await websocket.send_json(message)

    async def broadcast(self, message: dict, interview_id: int):
        """广播消息到面试房间"""
        if interview_id in self.active_connections:
            for connection in self.active_connections[interview_id]:
                await connection.send_json(message)


manager = ConnectionManager()


class InterviewProcessingState(str, Enum):
    IDLE = "idle"
    EVALUATING = "evaluating"
    FETCHING_QUESTION = "fetching_question"
    GENERATING_FOLLOWUP = "generating_followup"
    COMPLETING = "completing"


WS_STATUS_RULES = {
    "start": {InterviewStatus.PENDING.value},
    "answer": {InterviewStatus.IN_PROGRESS.value},
    "next_question": {InterviewStatus.IN_PROGRESS.value},
    "hint_request": {InterviewStatus.IN_PROGRESS.value},
    "complete": {
        InterviewStatus.PENDING.value,
        InterviewStatus.IN_PROGRESS.value,
    },
}


def with_processing_state(
    data: Optional[dict], state: InterviewProcessingState | str
) -> dict:
    payload = dict(data or {})
    payload["processing_state"] = (
        state.value if isinstance(state, InterviewProcessingState) else state
    )
    return payload


def auto_follow_up_terminal_event(
    should_follow_up: bool, follow_up_exists: bool
) -> str:
    if should_follow_up and follow_up_exists:
        return "follow_up_question"
    return "no_follow_up"


def answer_received_processing_state(should_follow_up: bool) -> InterviewProcessingState:
    if should_follow_up:
        return InterviewProcessingState.GENERATING_FOLLOWUP
    return InterviewProcessingState.IDLE


def websocket_action_allowed(interview_status: str, msg_type: str) -> bool:
    allowed_statuses = WS_STATUS_RULES.get(msg_type)
    if allowed_statuses is None:
        return True
    return interview_status in allowed_statuses


def websocket_action_error_message(interview_status: str, msg_type: str) -> str:
    if interview_status in {
        InterviewStatus.COMPLETED.value,
        InterviewStatus.CANCELLED.value,
    }:
        return "面试已结束，当前操作不可用"

    return f"当前状态 {interview_status} 不允许执行 {msg_type} 操作"


@router.websocket("/ws/interview/{interview_id}")
async def interview_websocket(
    websocket: WebSocket,
    interview_id: int,
    token: Optional[str] = Query(None),
):
    """
    面试WebSocket端点

    URL: /ws/interview/{id}?token={jwt}

    消息格式:
    {
        "type": "message_type",
        "data": {...}
    }

    消息类型:
    - start: 开始面试
    - answer: 候选人回答
    - next_question: 请求下一题
    - complete: 完成面试
    """
    # 验证token
    user = None
    if token:
        try:
            payload = decode_access_token(token)
            if payload is None:
                await websocket.close(code=4001, reason="Invalid token")
                return

            user = {
                "user_id": payload.get("sub"),
                "email": payload.get("email"),
                "role": payload.get("role"),
            }
        except Exception:
            await websocket.close(code=4001, reason="Invalid token")
            return

    # 连接
    await manager.connect(websocket, interview_id)

    # 创建数据库会话
    db = SessionLocal()
    service: InterviewService | None = None

    try:
        service = InterviewService(db)

        # 验证面试是否存在
        interview = service.get_interview(interview_id)
        if not interview:
            await manager.send_personal_message(
                {"type": "error", "data": {"message": "面试不存在"}},
                websocket,
            )
            await websocket.close(code=4004, reason="Interview not found")
            return

        # 发送初始状态（支持断线重连）
        session_data = service.restore_session(interview_id)
        if session_data is None:
            await manager.send_personal_message(
                {"type": "error", "data": {"message": "无法恢复面试会话"}},
                websocket,
            )
            await websocket.close(code=4004, reason="Interview session unavailable")
            return

        await manager.send_personal_message(
            {
                "type": "connected",
                    "data": with_processing_state({
                        "interview_id": interview_id,
                        "status": interview.status,
                        "current_question_idx": interview.current_question_idx,
                        "current_question": session_data["current_question"],
                        "current_phase": session_data["current_phase"],
                        "messages": session_data["messages"],
                    }, InterviewProcessingState.IDLE),
            },
            websocket,
        )

        # 消息循环
        while True:
            try:
                # 接收消息
                raw_data = await websocket.receive_text()
                message = json.loads(raw_data)

                msg_type = message.get("type")
                msg_data = message.get("data", {})

                interview = service.get_interview(interview_id)
                if interview is None:
                    await manager.send_personal_message(
                        {
                            "type": "error",
                            "data": with_processing_state(
                                {"message": "面试不存在"},
                                InterviewProcessingState.IDLE,
                            ),
                        },
                        websocket,
                    )
                    continue

                if not websocket_action_allowed(interview.status, msg_type):
                    await manager.send_personal_message(
                        {
                            "type": "error",
                            "data": with_processing_state(
                                {
                                    "message": websocket_action_error_message(
                                        interview.status, msg_type
                                    )
                                },
                                InterviewProcessingState.IDLE,
                            ),
                        },
                        websocket,
                    )
                    continue

                # 处理不同类型的消息
                if msg_type == "start":
                    # 开始面试
                    interview = service.start_interview(interview_id)
                    if interview:
                        await manager.send_personal_message(
                            {
                                "type": "processing_state",
                                "data": with_processing_state(
                                    {}, InterviewProcessingState.FETCHING_QUESTION
                                ),
                            },
                            websocket,
                        )
                        # 获取第一道题
                        question = service.get_next_question(interview_id)

                        # 记录面试官消息
                        if question:
                            service.add_message(
                                interview_id=interview_id,
                                role=MessageRole.INTERVIEWER.value,
                                content=question["question"],
                                question_id=question["id"],
                                question_category=question.get("category")
                                if question.get("category")
                                else None,
                            )

                        await manager.send_personal_message(
                            {
                                "type": "started",
                                "data": with_processing_state({
                                    "interview": interview.to_dict(),
                                    "current_phase": service.get_current_phase(interview),
                                    "question": question,
                                }, InterviewProcessingState.IDLE),
                            },
                            websocket,
                        )
                    else:
                        await manager.send_personal_message(
                            {
                                "type": "error",
                                "data": with_processing_state(
                                    {"message": "无法开始面试"},
                                    InterviewProcessingState.IDLE,
                                ),
                            },
                            websocket,
                        )

                elif msg_type == "answer":
                    # 处理候选人回答
                    await manager.send_personal_message(
                        {
                            "type": "processing_state",
                            "data": with_processing_state(
                                {}, InterviewProcessingState.EVALUATING
                            ),
                        },
                        websocket,
                    )
                    content = msg_data.get("content", "")
                    question_id = msg_data.get("question_id")
                    parent_question_id = msg_data.get("parent_question_id")
                    evaluation = await service.evaluate_answer_async(
                        interview_id=interview_id,
                        content=content,
                        question_id=question_id,
                        parent_question_id=parent_question_id,
                    )

                    # 保存回答
                    answer_msg = service.add_message(
                        interview_id=interview_id,
                        role=MessageRole.CANDIDATE.value,  # 使用candidate而非user
                        content=content,
                        question_id=question_id,
                        parent_question_id=parent_question_id,
                        score=evaluation.score,
                        feedback=evaluation.feedback,
                        evaluation_source=evaluation.source,
                        evaluation_breakdown=evaluation.breakdown,
                        evaluation_confidence=evaluation.confidence,
                    )

                    decision = service.should_auto_follow_up(
                        interview_id=interview_id,
                        answer=content,
                        score=evaluation.score,
                        question_id=question_id,
                        answer_message_id=answer_msg.id,
                    )

                    await manager.send_personal_message(
                        {
                            "type": "answer_received",
                            "data": with_processing_state({
                                "message": answer_msg.to_dict(),
                            }, answer_received_processing_state(decision.should_follow_up)),
                        },
                        websocket,
                    )

                    if decision.should_follow_up:
                        if evaluation.suggested_follow_up is None:
                            await manager.send_personal_message(
                                {
                                    "type": "processing_state",
                                    "data": with_processing_state(
                                        {}, InterviewProcessingState.GENERATING_FOLLOWUP
                                    ),
                                },
                                websocket,
                            )

                        follow_up = await service.handle_follow_up_generation(
                            interview_id=interview_id,
                            question_id=question_id,
                            answer_message_id=answer_msg.id,
                            answer_text=content,
                            intent_hint=decision.intent,
                            suggested_follow_up=evaluation.suggested_follow_up,
                        )

                        terminal_event = auto_follow_up_terminal_event(
                            decision.should_follow_up, bool(follow_up)
                        )

                        if terminal_event == "follow_up_question":
                            assert follow_up is not None
                            await manager.send_personal_message(
                                {
                                    "type": "follow_up_question",
                                    "data": with_processing_state(
                                        {
                                            "content": follow_up["question"]["question"],
                                            "question": follow_up["question"],
                                            "is_follow_up": True,
                                            "question_source": follow_up[
                                                "question_source"
                                            ],
                                            "intent": follow_up["intent"],
                                            "reason": follow_up["reason"],
                                            "depth": follow_up["depth"],
                                            "current_phase": service.get_current_phase(
                                                interview
                                            ),
                                        },
                                        InterviewProcessingState.IDLE,
                                    ),
                                },
                                websocket,
                            )
                        else:
                            await manager.send_personal_message(
                                {
                                    "type": "no_follow_up",
                                    "data": with_processing_state(
                                        {
                                            "message": "当前回答暂无继续追问，我们继续下一题。"
                                        },
                                        InterviewProcessingState.IDLE,
                                    ),
                                },
                                websocket,
                            )
                    else:
                        await manager.send_personal_message(
                            {
                                "type": "no_follow_up",
                                "data": with_processing_state(
                                    {"message": "当前回答暂无继续追问，我们继续下一题。"},
                                    InterviewProcessingState.IDLE,
                                ),
                            },
                            websocket,
                        )

                elif msg_type == "next_question":
                    # 请求下一题
                    await manager.send_personal_message(
                        {
                            "type": "processing_state",
                            "data": with_processing_state(
                                {}, InterviewProcessingState.FETCHING_QUESTION
                            ),
                        },
                        websocket,
                    )
                    # 先推进题号
                    interview = service.advance_question(interview_id)
                    if interview is None:
                        await manager.send_personal_message(
                            {
                                "type": "error",
                                "data": with_processing_state(
                                    {"message": "无法推进面试"},
                                    InterviewProcessingState.IDLE,
                                ),
                            },
                            websocket,
                        )
                        continue

                    if interview.status == InterviewStatus.COMPLETED.value:
                        # 面试结束
                        await manager.send_personal_message(
                            {
                                "type": "processing_state",
                                "data": with_processing_state(
                                    {}, InterviewProcessingState.COMPLETING
                                ),
                            },
                            websocket,
                        )
                        score = service.calculate_score(interview_id)
                        interview = service.complete_interview(interview_id, score)
                        if interview is None:
                            await manager.send_personal_message(
                                {
                                    "type": "error",
                                    "data": with_processing_state(
                                        {"message": "无法完成面试"},
                                        InterviewProcessingState.IDLE,
                                    ),
                                },
                                websocket,
                            )
                            continue

                        await manager.send_personal_message(
                            {
                                "type": "completed",
                                "data": with_processing_state({
                                    "interview": interview.to_dict(),
                                    "statistics": service.get_interview_statistics(
                                        interview_id
                                    ),
                                }, InterviewProcessingState.IDLE),
                            },
                            websocket,
                        )
                    else:
                        # 获取下一题
                        question = service.get_next_question(interview_id)

                        if question:
                            # 记录面试官消息
                            service.add_message(
                                interview_id=interview_id,
                                role=MessageRole.INTERVIEWER.value,
                                content=question["question"],
                                question_id=question["id"],
                                question_category=question.get("category")
                                if question.get("category")
                                else None,
                            )

                        await manager.send_personal_message(
                            {
                                "type": "question",
                                "data": with_processing_state({
                                    "question": question,
                                    "question_idx": interview.current_question_idx,
                                    "current_phase": service.get_current_phase(interview),
                                }, InterviewProcessingState.IDLE),
                            },
                            websocket,
                        )

                elif msg_type == "complete":
                    # 完成面试
                    await manager.send_personal_message(
                        {
                            "type": "processing_state",
                            "data": with_processing_state(
                                {}, InterviewProcessingState.COMPLETING
                            ),
                        },
                        websocket,
                    )
                    score = msg_data.get("score")
                    interview = service.complete_interview(interview_id, score)
                    if interview is None:
                        await manager.send_personal_message(
                            {
                                "type": "error",
                                "data": with_processing_state(
                                    {"message": "无法完成面试"},
                                    InterviewProcessingState.IDLE,
                                ),
                            },
                            websocket,
                        )
                        continue

                    await manager.send_personal_message(
                        {
                            "type": "completed",
                            "data": with_processing_state({
                                "interview": interview.to_dict(),
                                "statistics": service.get_interview_statistics(
                                    interview_id
                                ),
                            }, InterviewProcessingState.IDLE),
                        },
                        websocket,
                    )

                elif msg_type == "hint_request":
                    question_id = msg_data.get("question_id")
                    try:
                        hint = await service.request_hint(
                            interview_id=interview_id,
                            question_id=question_id,
                        )
                        await manager.send_personal_message(
                            {
                                "type": "hint",
                                "data": with_processing_state({
                                    "content": hint["content"],
                                    "source": hint["source"],
                                    "message_id": hint["message_id"],
                                }, InterviewProcessingState.IDLE),
                            },
                            websocket,
                        )
                    except Exception as exc:
                        await manager.send_personal_message(
                            {
                                "type": "error",
                                "data": with_processing_state(
                                    {"message": str(exc)},
                                    InterviewProcessingState.IDLE,
                                ),
                            },
                            websocket,
                        )

                elif msg_type == "ping":
                    # 心跳
                    await manager.send_personal_message(
                        {
                            "type": "pong",
                            "data": with_processing_state(
                                {"timestamp": serialize_utc_datetime(utc_now_naive())},
                                InterviewProcessingState.IDLE,
                            ),
                        },
                        websocket,
                    )

                else:
                    await manager.send_personal_message(
                        {
                            "type": "error",
                            "data": with_processing_state(
                                {"message": f"未知消息类型: {msg_type}"},
                                InterviewProcessingState.IDLE,
                            ),
                        },
                        websocket,
                    )

            except json.JSONDecodeError:
                await manager.send_personal_message(
                    {
                        "type": "error",
                        "data": with_processing_state(
                            {"message": "无效的JSON格式"},
                            InterviewProcessingState.IDLE,
                        ),
                    },
                    websocket,
                )

    except WebSocketDisconnect:
        manager.disconnect(websocket, interview_id)

    except Exception as e:
        # 发送错误消息
        try:
            await manager.send_personal_message(
                {
                    "type": "error",
                    "data": with_processing_state(
                        {"message": str(e)}, InterviewProcessingState.IDLE
                    ),
                },
                websocket,
            )
        except Exception:
            pass
        manager.disconnect(websocket, interview_id)

    finally:
        db.close()


# REST API端点（用于创建面试会话等操作）
from fastapi import HTTPException, status, Depends
from fastapi.security import OAuth2PasswordBearer
from pydantic import BaseModel

from app.schemas.job_category import JobCategoryId

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login")


class CreateInterviewRequest(BaseModel):
    """创建面试请求"""

    resume_id: Optional[int] = None
    job_id: Optional[int] = None
    match_id: Optional[int] = None
    question_count: int = 10
    categories: Optional[List[str]] = None
    job_category: Optional[JobCategoryId] = None


class InterviewResponse(BaseModel):
    """面试响应"""

    id: int
    user_id: int
    resume_id: Optional[int]
    job_id: Optional[int]
    match_id: Optional[int]
    status: str
    current_question_idx: int
    started_at: Optional[str]
    completed_at: Optional[str]
    score: Optional[float]
    question_count: int
    categories: Optional[List[str]]
    job_category: Optional[JobCategoryId]
    created_at: str
    updated_at: str

    class Config:
        from_attributes = True


# 创建REST路由
rest_router = APIRouter(prefix="/interview", tags=["面试管理"])


def get_current_user_id(token: str = Depends(oauth2_scheme)) -> int:
    """从token获取当前用户ID"""
    try:
        payload = decode_access_token(token)
        if payload is None:
            raise ValueError("invalid token payload")

        user_id = payload.get("sub")
        if user_id is None:
            raise ValueError("missing user id")

        return int(user_id)
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="无效的认证凭据",
        )


@rest_router.post("/sessions", response_model=InterviewResponse)
async def create_interview_session(
    request: CreateInterviewRequest,
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    """
    创建新的面试会话

    创建后使用WebSocket连接: /ws/interview/{id}?token={jwt}
    """
    service = InterviewService(db)
    try:
        interview = service.create_interview(
            user_id=user_id,
            resume_id=request.resume_id,
            job_id=request.job_id,
            match_id=request.match_id,
            question_count=request.question_count,
            categories=request.categories,
            job_category=request.job_category,
        )
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return InterviewResponse(**interview.to_dict())


@rest_router.get("/sessions", response_model=List[InterviewResponse])
async def list_interview_sessions(
    limit: int = Query(20, ge=1, le=100),
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    """获取用户的面试列表"""
    service = InterviewService(db)
    interviews = service.get_user_interviews(user_id, limit)
    return [InterviewResponse(**i.to_dict()) for i in interviews]


@rest_router.get("/sessions/{interview_id}", response_model=InterviewResponse)
async def get_interview_session(
    interview_id: int,
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    """获取面试详情"""
    service = InterviewService(db)
    interview = service.get_interview(interview_id)

    if not interview:
        raise HTTPException(status_code=404, detail="面试不存在")

    if interview.user_id != user_id:
        raise HTTPException(status_code=403, detail="无权访问此面试")

    return InterviewResponse(**interview.to_dict())


@rest_router.get("/sessions/{interview_id}/statistics")
async def get_interview_statistics(
    interview_id: int,
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    """获取面试统计信息"""
    service = InterviewService(db)
    interview = service.get_interview(interview_id)

    if not interview:
        raise HTTPException(status_code=404, detail="面试不存在")

    if interview.user_id != user_id:
        raise HTTPException(status_code=403, detail="无权访问此面试")

    return service.get_interview_statistics(interview_id)
