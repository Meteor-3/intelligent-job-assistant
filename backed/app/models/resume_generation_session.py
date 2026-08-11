# Resume Generation Session Model (DEPRECATED)
# 简历生成会话模型 - 包含对话状态机，该功能已弃用，前端无入口
import json
from datetime import datetime
from enum import Enum as PyEnum
from typing import List, Dict, Any, Optional

from sqlalchemy import Column, Integer, String, Text, DateTime, ForeignKey, Enum
from sqlalchemy.orm import relationship

from app.core.database import Base
from app.core.datetime_utils import serialize_utc_datetime, utc_now_naive


class GenerationState(str, PyEnum):
    """简历生成对话状态机状态

    状态流转:
    init -> collecting_basic -> collecting_education -> collecting_work
    -> collecting_skills -> collecting_projects -> generating -> reviewing -> completed
    """

    INIT = "init"  # 初始状态
    COLLECTING_BASIC = "collecting_basic"  # 收集基本信息
    COLLECTING_EDUCATION = "collecting_education"  # 收集教育背景
    COLLECTING_WORK = "collecting_work"  # 收集工作经历
    COLLECTING_SKILLS = "collecting_skills"  # 收集技能
    COLLECTING_PROJECTS = "collecting_projects"  # 收集项目经验
    GENERATING = "generating"  # AI生成中
    REVIEWING = "reviewing"  # 用户审阅中
    COMPLETED = "completed"  # 已完成


class ResumeGenerationSession(Base):
    """简历生成会话模型

    每轮对话都会保存到数据库，防止页面刷新丢失数据。
    使用状态机管理对话流程。
    """

    __tablename__ = "resume_generation_sessions"
    __table_args__ = {"extend_existing": True}

    # 主键 - 遵循数据契约: 使用 id
    id = Column(Integer, primary_key=True, index=True)

    # 关联用户
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True)

    # 会话标题/名称
    title = Column(String(200), default="新简历生成会话")

    # 当前状态 - 遵循数据契约: 使用 status
    status = Column(Enum(GenerationState), default=GenerationState.INIT, nullable=False)

    # 对话历史 - JSON格式存储，每轮对话都保存
    # 格式: [{"role": "user|assistant", "content": "...", "timestamp": "...", "metadata": {}}]
    conversation_history = Column(Text, default="[]")

    # 已收集的简历数据 - JSON格式
    # 包含: basic_info, education, work_experience, skills, projects 等
    collected_data = Column(Text, default="{}")

    # AI生成的简历内容 - JSON格式
    generated_resume = Column(Text, nullable=True)

    # 最终保存的简历ID（关联到 Resume 表）
    final_resume_id = Column(Integer, ForeignKey("resumes.id"), nullable=True)

    # 时间戳 - 遵循数据契约: 使用 created_at, updated_at
    created_at = Column(DateTime, default=utc_now_naive, nullable=False)
    updated_at = Column(
        DateTime, default=utc_now_naive, onupdate=utc_now_naive, nullable=False
    )

    # 关联关系
    user = relationship("User", back_populates="generation_sessions")
    final_resume = relationship("Resume", back_populates="generation_session")

    def __repr__(self):
        return f"<ResumeGenerationSession(id={self.id}, status={self.status}, user_id={self.user_id})>"

    # ============== 状态机方法 ==============

    def can_transition_to(self, new_state: GenerationState) -> bool:
        """检查状态转换是否合法"""
        transitions = {
            GenerationState.INIT: [GenerationState.COLLECTING_BASIC],
            GenerationState.COLLECTING_BASIC: [
                GenerationState.COLLECTING_EDUCATION,
                GenerationState.GENERATING,
            ],
            GenerationState.COLLECTING_EDUCATION: [
                GenerationState.COLLECTING_WORK,
                GenerationState.GENERATING,
            ],
            GenerationState.COLLECTING_WORK: [
                GenerationState.COLLECTING_SKILLS,
                GenerationState.GENERATING,
            ],
            GenerationState.COLLECTING_SKILLS: [
                GenerationState.COLLECTING_PROJECTS,
                GenerationState.GENERATING,
            ],
            GenerationState.COLLECTING_PROJECTS: [GenerationState.GENERATING],
            GenerationState.GENERATING: [GenerationState.REVIEWING],
            GenerationState.REVIEWING: [
                GenerationState.GENERATING,  # 重新生成
                GenerationState.COMPLETED,
            ],
            GenerationState.COMPLETED: [GenerationState.REVIEWING],  # 重新编辑
        }
        raw_status = getattr(self, "status", None)
        if isinstance(raw_status, GenerationState):
            current_status = raw_status
        else:
            try:
                current_status = GenerationState(str(raw_status))
            except ValueError:
                return False
        allowed = transitions.get(current_status, [])
        return new_state in allowed

    def transition_to(self, new_state: GenerationState) -> bool:
        """执行状态转换，返回是否成功"""
        if self.can_transition_to(new_state):
            self.status = new_state
            return True
        return False

    # ============== 对话历史方法 ==============

    def get_conversation_history(self) -> List[Dict[str, Any]]:
        """获取对话历史"""
        raw_history = getattr(self, "conversation_history", "[]")
        if not isinstance(raw_history, str):
            raw_history = "[]"
        try:
            return json.loads(raw_history or "[]")
        except json.JSONDecodeError:
            return []

    def add_message(
        self, role: str, content: str, metadata: Optional[Dict] = None
    ) -> None:
        """添加对话消息到历史记录"""
        history = self.get_conversation_history()
        message = {
            "role": role,
            "content": content,
            "timestamp": serialize_utc_datetime(utc_now_naive()),
            "metadata": metadata or {},
        }
        history.append(message)
        self.conversation_history = json.dumps(history, ensure_ascii=False)

    def get_messages_for_ai(self, limit: Optional[int] = None) -> List[Dict[str, str]]:
        """获取用于AI对话的消息列表（仅包含 role 和 content）"""
        history = self.get_conversation_history()
        messages = [{"role": msg["role"], "content": msg["content"]} for msg in history]
        if limit:
            messages = messages[-limit:]
        return messages

    # ============== 简历数据方法 ==============

    def get_collected_data(self) -> Dict[str, Any]:
        """获取已收集的简历数据"""
        raw_data = getattr(self, "collected_data", "{}")
        if not isinstance(raw_data, str):
            raw_data = "{}"
        try:
            return json.loads(raw_data or "{}")
        except json.JSONDecodeError:
            return {}

    def update_collected_data(self, section: str, data: Any) -> None:
        """更新指定部分的简历数据"""
        collected = self.get_collected_data()
        collected[section] = data
        self.collected_data = json.dumps(collected, ensure_ascii=False)

    def get_generated_resume(self) -> Optional[Dict[str, Any]]:
        """获取AI生成的简历内容"""
        raw_resume = getattr(self, "generated_resume", None)
        if not isinstance(raw_resume, str) or not raw_resume:
            return None
        try:
            return json.loads(raw_resume)
        except json.JSONDecodeError:
            return None

    def set_generated_resume(self, resume_data: Dict[str, Any]) -> None:
        """设置AI生成的简历内容"""
        self.generated_resume = json.dumps(resume_data, ensure_ascii=False)

    # ============== 状态检测方法 ==============

    def get_progress(self) -> Dict[str, Any]:
        """获取当前进度信息"""
        collected = self.get_collected_data()

        sections = {
            "basic_info": bool(collected.get("basic_info")),
            "education": bool(collected.get("education")),
            "work_experience": bool(collected.get("work_experience")),
            "skills": bool(collected.get("skills")),
            "projects": bool(collected.get("projects")),
        }

        completed = sum(1 for v in sections.values() if v)
        total = len(sections)

        return {
            "current_state": self.status.value,
            "progress_percent": int((completed / total) * 100) if total > 0 else 0,
            "sections_completed": sections,
            "total_sections": total,
            "completed_count": completed,
            "conversation_turns": len(self.get_conversation_history()),
        }
