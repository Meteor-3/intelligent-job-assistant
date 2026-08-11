# Resume Generator Service (DEPRECATED)
# 简历生成服务 - 已弃用，前端无入口，保留代码仅供后续参考 - 处理AI对话和状态管理

import json
import asyncio
from typing import AsyncGenerator, Dict, Any, Optional, List, cast
from datetime import datetime

from sqlalchemy.orm import Session

from app.models.resume_generation_session import (
    ResumeGenerationSession,
    GenerationState,
)
from app.models import Resume
from app.models.user import User
from app.core.logger import setup_logger
from app.core.config import get_settings
from app.services.ai_client import AIClient

logger = setup_logger(__name__)


class ResumeGeneratorService:
    """简历生成服务

    负责:
    - 处理用户对话输入
    - 管理对话状态流转
    - 调用AI生成简历内容
    - 流式返回AI响应 (SSE)
    """

    # Category-aware prompt additions for skills and examples
    CATEGORY_CONFIG = {
        "technology": {
            "skills_examples": "编程语言（Python、Java、JavaScript等）、开发框架（React、Spring等）、数据库（MySQL、MongoDB等）、工具（Git、Docker等）",
            "project_tech_label": "技术栈",
            "project_tech_examples": '["技术1", "技术2"]',
            "subcategory": "项目经验",
        },
        "finance": {
            "skills_examples": "财务分析、会计核算、税务筹划、审计实务、Excel建模、财务报表编制、成本控制、预算管理",
            "project_tech_label": "使用工具/方法",
            "project_tech_examples": '["Excel高级函数", "财务建模", "ERP系统"]',
            "subcategory": "财务项目/案例",
        },
        "sales": {
            "skills_examples": "市场调研、品牌推广、活动策划、渠道拓展、客户运营、CRM管理、数据分析、商务谈判",
            "project_tech_label": "使用工具/方法",
            "project_tech_examples": '["数据分析工具", "CRM系统", "市场调研方法"]',
            "subcategory": "市场项目/案例",
        },
    }

    # Base prompt templates with placeholders for category-specific content
    def _get_state_prompts(self, category: str = "technology") -> Dict[str, str]:
        """Get category-aware state prompts"""
        config = self.CATEGORY_CONFIG.get(category, self.CATEGORY_CONFIG["technology"])
        skills_examples = config["skills_examples"]
        project_tech_label = config["project_tech_label"]
        project_tech_examples = config["project_tech_examples"]
        subcategory = config["subcategory"]

        return {
            GenerationState.INIT: f"""你是专业的简历顾问。用户想要创建一份新简历。

请友好地打招呼，并简要说明你将通过对话帮助用户逐步完善简历信息。

你需要收集以下信息:
1. 基本信息（姓名、联系方式等）
2. 教育背景
3. 工作经历
4. 技能特长
5. {subcategory}（可选）

请开始对话，询问用户的基本信息。""",
            GenerationState.COLLECTING_BASIC: """你正在收集用户的基本信息。

请根据对话上下文，判断是否已经收集到足够的基本信息（姓名、电话、邮箱、求职意向等）。
- 如果信息不足，继续询问缺失的信息
- 如果信息足够，确认信息并询问是否进入教育背景部分

始终以友好、专业的语气对话。""",
            GenerationState.COLLECTING_EDUCATION: """你正在收集用户的教育背景。

请收集:
- 学校名称
- 专业
- 学历（本科/硕士/博士等）
- 在校时间

可以询问多段教育经历。确认完成后再进入工作经历部分。""",
            GenerationState.COLLECTING_WORK: """你正在收集用户的工作经历。

请收集:
- 公司名称
- 职位
- 工作时间
- 主要职责和成就

可以询问多段工作经历。确认完成后再进入技能部分。""",
            GenerationState.COLLECTING_SKILLS: f"""你正在收集用户的技能特长。

请收集:
- 专业技能（{skills_examples}）
- 软技能（沟通、领导力等）
- 证书资质

确认完成后再进入{subcategory}部分（可选）。""",
            GenerationState.COLLECTING_PROJECTS: f"""你正在收集用户的{subcategory}（可选）。

请收集:
- 项目名称
- 项目描述
- 个人职责
- {project_tech_label}

如果用户没有{subcategory}或不想提供，可以直接跳过。确认完成后，告诉用户你将生成简历。""",
            GenerationState.GENERATING: f"""你已经收集了所有必要信息，现在需要生成简历。

根据之前收集的所有信息，生成一份结构化的JSON格式简历，包含:
{{
    "personal_info": {{
        "name": "姓名",
        "phone": "电话",
        "email": "邮箱",
        "target_position": "求职意向"
    }},
    "education": [
        {{
            "school": "学校",
            "major": "专业",
            "degree": "学历",
            "time": "时间"
        }}
    ],
    "work_experience": [
        {{
            "company": "公司",
            "position": "职位",
            "time": "时间",
            "description": "职责描述"
        }}
    ],
    "skills": ["技能1", "技能2"],
    "projects": [
        {{
            "name": "项目名称",
            "description": "项目描述",
            "role": "个人职责",
            "tech_stack": {project_tech_examples}
        }}
    ]
}}

请直接输出JSON，不要包含其他文字。""",
            GenerationState.REVIEWING: """简历已生成，用户正在审阅。

- 回答用户关于简历的问题
- 根据用户反馈修改简历内容
- 当用户表示满意时，提示可以保存简历

保持专业、友好的态度。""",
        }

    def __init__(self, db: Session):
        self.db = db
        self.settings = get_settings()
        self.ai_client = AIClient(self.settings)

    def get_or_create_session(self, user_id: int) -> ResumeGenerationSession:
        """获取或创建用户的活跃会话"""
        # 查找用户最新的未完成会话
        session_status_column = cast(Any, ResumeGenerationSession.status)
        session = (
            self.db.query(ResumeGenerationSession)
            .filter(
                ResumeGenerationSession.user_id == user_id,
                session_status_column != GenerationState.COMPLETED,
            )
            .order_by(ResumeGenerationSession.updated_at.desc())
            .first()
        )

        if not session:
            # 创建新会话
            session = ResumeGenerationSession(user_id=user_id)
            self.db.add(session)
            self.db.commit()
            self.db.refresh(session)
            logger.info(f"Created new session {session.id} for user {user_id}")

        return session

    def get_session(self, session_id: int) -> Optional[ResumeGenerationSession]:
        """获取指定会话"""
        return (
            self.db.query(ResumeGenerationSession)
            .filter(ResumeGenerationSession.id == session_id)
            .first()
        )

    async def process_message(
        self,
        session_id: int,
        message: str,
        user_id: Optional[int] = None,
    ) -> AsyncGenerator[str, None]:
        """处理用户消息，流式返回AI响应

        Yields:
            str: AI响应的字符流
        """
        session = self.get_session(session_id)
        if not session:
            yield "会话不存在"
            return

        # 获取用户岗位类别（用于个性化提示词）
        category = self._get_user_category(user_id)

        # 保存用户消息
        session.add_message("user", message)

        # 检测状态流转
        await self._detect_state_transition(session, message)

        # 构建消息列表（传入岗位类别）
        messages = self._build_messages(session, category)

        # 调用AI并流式返回
        full_response = ""
        async for char in self._call_ai_stream(session, messages):
            full_response += char
            yield char

        # 保存AI响应
        session.add_message("assistant", full_response)

        # 提取结构化数据
        await self._extract_structured_data(session, full_response)

        self.db.commit()

    def _get_user_category(self, user_id: Optional[int]) -> str:
        """获取用户岗位类别，默认返回technology保持向后兼容"""
        if not user_id:
            return "technology"
        try:
            user = self.db.query(User).filter(User.id == user_id).first()
            if user:
                category = getattr(user, "category", None)
                if category:
                    return str(category)
        except Exception as e:
            logger.warning(f"Failed to get user category: {e}")
        return "technology"

    def _build_messages(
        self, session: ResumeGenerationSession, category: str = "technology"
    ) -> List[Dict[str, str]]:
        """构建发送给AI的消息列表"""
        messages = []

        # 添加系统提示（根据岗位类别定制）
        state = session.status
        collected_data = session.get_collected_data()

        state_prompts = self._get_state_prompts(category)
        # Get state value, handling both enum and string cases
        state_value = str(state.value if hasattr(state, "value") else state)
        system_prompt = state_prompts.get(state_value, state_prompts["init"])
        system_prompt = system_prompt.format(collected_data=collected_data)

        messages.append({"role": "system", "content": system_prompt})

        # 添加历史对话（最近10轮）
        history = session.get_messages_for_ai(limit=10)
        messages.extend(history)

        return messages

    async def _call_ai_stream(
        self, session: ResumeGenerationSession, messages: List[Dict[str, str]]
    ) -> AsyncGenerator[str, None]:
        """调用 DeepSeek AI API，流式返回响应"""
        async for chunk in self.ai_client.chat(
            messages,
            stream=True,
            temperature=0.7,
            max_tokens=2000,
        ):
            yield chunk

    async def _detect_state_transition(
        self, session: ResumeGenerationSession, message: str
    ) -> None:
        """检测是否需要状态流转"""
        message_lower = message.lower()
        collected = session.get_collected_data()

        # 根据当前状态和消息内容判断是否需要流转
        current_state = cast(GenerationState, session.status)

        if current_state == GenerationState.INIT:
            if any(keyword in message_lower for keyword in ["开始", "创建", "新建"]):
                session.transition_to(GenerationState.COLLECTING_BASIC)

        elif current_state == GenerationState.COLLECTING_BASIC:
            # 检测是否已收集基本信息
            if collected.get("basic_info") or len(message) > 20:
                session.transition_to(GenerationState.COLLECTING_EDUCATION)

        elif current_state == GenerationState.COLLECTING_EDUCATION:
            if "跳过" in message_lower or collected.get("education"):
                session.transition_to(GenerationState.COLLECTING_WORK)

        elif current_state == GenerationState.COLLECTING_WORK:
            if "跳过" in message_lower or collected.get("work_experience"):
                session.transition_to(GenerationState.COLLECTING_SKILLS)

        elif current_state == GenerationState.COLLECTING_SKILLS:
            if "跳过" in message_lower or collected.get("skills"):
                session.transition_to(GenerationState.COLLECTING_PROJECTS)

        elif current_state == GenerationState.COLLECTING_PROJECTS:
            if any(
                keyword in message_lower for keyword in ["生成", "完成", "没有", "跳过"]
            ):
                session.transition_to(GenerationState.GENERATING)

        elif current_state == GenerationState.GENERATING:
            # 生成完成后自动进入审阅状态
            if session.get_generated_resume() is not None:
                session.transition_to(GenerationState.REVIEWING)

        elif current_state == GenerationState.REVIEWING:
            if any(keyword in message_lower for keyword in ["保存", "完成", "确认"]):
                session.transition_to(GenerationState.COMPLETED)

    async def _extract_structured_data(
        self, session: ResumeGenerationSession, ai_response: str
    ) -> None:
        """从AI响应中提取结构化数据"""
        # 根据当前状态提取对应的数据
        state = cast(GenerationState, session.status)

        try:
            # 尝试解析JSON
            if "{" in ai_response and "}" in ai_response:
                json_start = ai_response.find("{")
                json_end = ai_response.rfind("}") + 1
                json_str = ai_response[json_start:json_end]
                data = json.loads(json_str)

                if state == GenerationState.GENERATING:
                    session.set_generated_resume(data)
                elif state == GenerationState.COLLECTING_BASIC:
                    session.update_collected_data("basic_info", data)
                elif state == GenerationState.COLLECTING_EDUCATION:
                    session.update_collected_data(
                        "education", data.get("education", data)
                    )
                elif state == GenerationState.COLLECTING_WORK:
                    session.update_collected_data(
                        "work_experience", data.get("work_experience", data)
                    )
                elif state == GenerationState.COLLECTING_SKILLS:
                    session.update_collected_data("skills", data.get("skills", data))
                elif state == GenerationState.COLLECTING_PROJECTS:
                    session.update_collected_data(
                        "projects", data.get("projects", data)
                    )

        except json.JSONDecodeError:
            # 非JSON响应，尝试文本解析
            if state == GenerationState.COLLECTING_BASIC:
                # 简单解析基本信息
                session.update_collected_data("basic_info", {"raw": ai_response})

    def get_preview(self, session_id: int) -> Optional[Dict[str, Any]]:
        """获取简历预览"""
        session = self.get_session(session_id)
        if not session:
            return None

        generated = session.get_generated_resume()
        if not generated:
            # 如果还没有生成，返回已收集的数据
            return {
                "status": "draft",
                "collected_data": session.get_collected_data(),
                "progress": session.get_progress(),
            }

        return {
            "status": "generated",
            "resume": generated,
            "progress": session.get_progress(),
        }

    def export_resume(
        self, session_id: int, format: str = "json"
    ) -> Optional[Dict[str, Any]]:
        """导出简历

        Args:
            format: 导出格式，支持 "json", "markdown", "html"
        """
        session = self.get_session(session_id)
        if not session:
            return None

        generated = session.get_generated_resume()
        if not generated:
            return None

        if format == "json":
            return {
                "format": "json",
                "content": json.dumps(generated, ensure_ascii=False, indent=2),
                "filename": f"resume_{session_id}.json",
            }
        elif format == "markdown":
            markdown = self._convert_to_markdown(generated)
            return {
                "format": "markdown",
                "content": markdown,
                "filename": f"resume_{session_id}.md",
            }
        elif format == "html":
            html = self._convert_to_html(generated)
            return {
                "format": "html",
                "content": html,
                "filename": f"resume_{session_id}.html",
            }

        return None

    def _convert_to_markdown(self, resume_data: Dict[str, Any]) -> str:
        """转换为Markdown格式"""
        md = ["# 个人简历", ""]

        # 个人信息
        basic = resume_data.get("personal_info", {})
        if basic:
            md.append(f"**姓名**: {basic.get('name', 'N/A')}")
            md.append(f"**电话**: {basic.get('phone', 'N/A')}")
            md.append(f"**邮箱**: {basic.get('email', 'N/A')}")
            md.append("")

        # 教育背景
        education = resume_data.get("education", [])
        if education:
            md.append("## 教育背景")
            for edu in education:
                md.append(
                    f"- **{edu.get('school', 'N/A')}** - {edu.get('degree', 'N/A')}"
                )
                md.append(f"  {edu.get('time', 'N/A')}")
            md.append("")

        # 工作经历
        work = resume_data.get("work_experience", [])
        if work:
            md.append("## 工作经历")
            for w in work:
                md.append(
                    f"- **{w.get('company', 'N/A')}** - {w.get('position', 'N/A')}"
                )
                md.append(f"  {w.get('time', 'N/A')}")
                md.append(f"  {w.get('description', '')}")
            md.append("")

        # 技能
        skills = resume_data.get("skills", [])
        if skills:
            md.append("## 技能特长")
            md.append(", ".join(skills) if isinstance(skills, list) else str(skills))
            md.append("")

        return "\n".join(md)

    def _convert_to_html(self, resume_data: Dict[str, Any]) -> str:
        """转换为HTML格式"""
        md = self._convert_to_markdown(resume_data)
        # 简单转换，实际可以使用 markdown 库
        html = f"""
<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <title>个人简历</title>
    <style>
        body {{ font-family: Arial, sans-serif; max-width: 800px; margin: 0 auto; padding: 20px; }}
        h1 {{ color: #333; border-bottom: 2px solid #2563EB; padding-bottom: 10px; }}
        h2 {{ color: #2563EB; margin-top: 20px; }}
    </style>
</head>
<body>
    <pre>{md}</pre>
</body>
</html>
        """
        return html

    def save_resume(
        self,
        session_id: int,
        user_id: Optional[int] = None,
        title: Optional[str] = None,
    ) -> Optional[ResumeGenerationSession]:
        """保存简历到数据库

        注意：根据decisions.md，Resume模型用于文件上传，不用于存储AI生成内容。
        AI生成的简历内容保存在ResumeGenerationSession.generated_resume字段中。
        本方法只是将会话标记为已完成，并更新标题。
        """
        session = self.get_session(session_id)
        if not session:
            return None

        generated = session.get_generated_resume()
        if not generated:
            return None

        # 更新会话状态为已完成
        if title:
            setattr(session, "title", title)
        session.status = GenerationState.COMPLETED

        self.db.commit()
        self.db.refresh(session)

        logger.info(f"Resume session saved: {session.id} with title: {session.title}")
        return session

    def get_user_sessions(
        self, user_id: int, skip: int = 0, limit: int = 10
    ) -> List[ResumeGenerationSession]:
        """获取用户的所有会话"""
        return (
            self.db.query(ResumeGenerationSession)
            .filter(ResumeGenerationSession.user_id == user_id)
            .order_by(ResumeGenerationSession.updated_at.desc())
            .offset(skip)
            .limit(limit)
            .all()
        )


# 服务实例工厂
def get_resume_generator_service(db: Session) -> ResumeGeneratorService:
    return ResumeGeneratorService(db)
