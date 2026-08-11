# Report Service
# 复盘报告业务逻辑

from datetime import datetime
from typing import Dict, Any, List, Optional
from io import BytesIO

from sqlalchemy.orm import Session
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    PageBreak,
)
from reportlab.lib import colors
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

from app.core.constants import SCORE_THRESHOLDS
from app.core.datetime_utils import serialize_utc_datetime
from app.models.interview import (
    Interview,
    InterviewMessage,
    InterviewStatus,
    MessageRole,
)
from app.models.job_description import JobDescription
from app.models.match_result import MatchResult
from app.models.user import User


DEFAULT_JOB_CATEGORY = "technology"
SUPPORTED_JOB_CATEGORIES = {"technology", "finance", "sales"}
LEGACY_JOB_CATEGORY_ALIASES = {
    "technical": "technology",
}


CATEGORY_SCORE_FEEDBACK = {
    "Python": "Python 相关回答得分偏低，建议补充语言特性、工程实践和典型应用场景的理解。",
    "Web开发": "Web 开发相关表现仍有提升空间，建议加强接口设计、性能优化和框架实践的准备。",
    "数据库": "数据库题目得分偏低，建议复习建模、索引、事务与查询优化等核心知识。",
    "算法": "算法题表现较弱，建议加强时间复杂度分析和常见题型训练。",
    "系统设计": "系统设计类回答可以更完整，建议练习架构拆解、容量预估和关键权衡表达。",
    "财务分析": "财务分析类回答得分偏低，建议加强报表拆解、指标联动和经营结论表达。",
    "会计核算": "会计核算类回答仍可加强，建议补充确认计量、分录和期末处理等基础能力。",
    "税务筹划": "税务相关表现较弱，建议系统复习税种规则、申报流程和常见合规要点。",
    "审计实务": "审计实务类回答得分偏低，建议补充审计流程、证据获取和风险识别方法。",
    "成本控制": "成本控制类回答仍有提升空间，建议增加预算、分析框架和落地案例。",
    "市场调研": "市场调研类回答偏弱，建议加强调研框架、样本设计和结论转化能力。",
    "品牌推广": "品牌推广类表现仍可加强，建议补充品牌定位、传播策略和效果评估案例。",
    "活动策划": "活动策划类回答可以更完整，建议增加目标拆解、执行细节和复盘方法。",
    "渠道拓展": "渠道拓展类得分偏低，建议准备渠道策略、合作推进和结果评估的具体案例。",
    "客户运营": "客户运营类回答仍可加强，建议补充分层运营、留存提升和服务优化的方法。",
}


def _normalize_job_category(job_category: Optional[str]) -> str:
    if not job_category:
        return DEFAULT_JOB_CATEGORY

    normalized = LEGACY_JOB_CATEGORY_ALIASES.get(job_category, job_category)
    if normalized in SUPPORTED_JOB_CATEGORIES:
        return normalized

    return DEFAULT_JOB_CATEGORY


def calculate_skill_scores(
    messages: List[InterviewMessage], job_category: Optional[str] = None
) -> Dict[str, Any]:
    """
    计算各技能维度评分

    基于InterviewMessage.score计算各维度评分和总分

    Args:
        messages: 面试消息列表

    Returns:
        包含总分和各维度评分的字典
    """
    # 提取候选人回答（带评分的）
    candidate_answers = [
        m
        for m in messages
        if m.role == MessageRole.CANDIDATE.value and m.score is not None
    ]

    if not candidate_answers:
        return {
            "total_score": 0,
            "skill_scores": {},
            "category_scores": {},
            "answer_count": 0,
            "evaluated_count": 0,
            "follow_up_count": 0,
            "score_distribution": {"high": 0, "medium": 0, "low": 0},
        }

    # 计算总分（平均分）
    scores = [float(m.score) for m in candidate_answers if m.score is not None]
    total_score = round(sum(scores) / len(scores), 1)

    follow_up_count = len([m for m in messages if m.is_follow_up])
    score_distribution = {
        "high": len(
            [score for score in scores if score >= SCORE_THRESHOLDS["excellent"]]
        ),
        "medium": len(
            [
                score
                for score in scores
                if SCORE_THRESHOLDS["good"] <= score < SCORE_THRESHOLDS["excellent"]
            ]
        ),
        "low": len([score for score in scores if score < SCORE_THRESHOLDS["good"]]),
    }

    interviewer_category_by_question = {
        msg.question_id: msg.question_category
        for msg in messages
        if msg.role == MessageRole.INTERVIEWER.value
        and msg.question_id is not None
        and msg.question_category
    }

    category_buckets: Dict[str, List[float]] = {}
    category_counts: Dict[str, int] = {}
    for answer in candidate_answers:
        candidate_question_ids = [
            question_id
            for question_id in (answer.question_id, answer.parent_question_id)
            if question_id is not None
        ]
        if not candidate_question_ids:
            continue

        question_category = next(
            (
                interviewer_category_by_question.get(question_id)
                for question_id in candidate_question_ids
                if interviewer_category_by_question.get(question_id)
            ),
            None,
        )
        if not question_category or answer.score is None:
            continue

        category_buckets.setdefault(question_category, []).append(float(answer.score))
        category_counts[question_category] = category_counts.get(question_category, 0) + 1

    category_scores = {}
    for category_name, category_values in category_buckets.items():
        avg_score = round(sum(category_values) / len(category_values), 1)
        display_name = (
            f"{category_name}（题量较少，仅供参考）"
            if category_counts.get(category_name, 0) < 3
            else category_name
        )
        category_scores[display_name] = avg_score

    return {
        "total_score": min(100, max(0, total_score)),
        "skill_scores": {},
        "category_scores": category_scores,
        "answer_count": len(
            [m for m in messages if m.role == MessageRole.CANDIDATE.value]
        ),
        "evaluated_count": len(candidate_answers),
        "follow_up_count": follow_up_count,
        "score_distribution": score_distribution,
    }


def generate_suggestions(
    skill_scores: Dict[str, float],
    category_scores: Dict[str, float],
    messages: List[InterviewMessage],
    total_score: float,
    job_category: Optional[str] = None,
) -> List[str]:
    """
    生成面试建议

    基于评分结果和面试内容生成改进建议

    Args:
        skill_scores: 各技能维度评分
        messages: 面试消息列表
        total_score: 总分

    Returns:
        建议列表
    """
    suggestions = []

    # 基于总分给出总体评价
    if total_score >= SCORE_THRESHOLDS["excellent"]:
        suggestions.append("整体表现优秀，继续保持！")
    elif total_score >= SCORE_THRESHOLDS["good"]:
        suggestions.append("表现良好，仍有提升空间。")
    elif total_score >= SCORE_THRESHOLDS["pass"]:
        suggestions.append("基本达标，建议加强基础知识学习。")
    else:
        suggestions.append("需要系统性地提升面试技能。")

    # 分析追问情况
    follow_up_count = len([m for m in messages if m.is_follow_up])
    if follow_up_count > 3:
        suggestions.append(
            f"本次面试共有{follow_up_count}次追问，说明面试官对你的回答有深入挖掘的兴趣，建议准备更深入的答案。"
        )

    low_score_count = len(
        [
            m
            for m in messages
            if m.role == MessageRole.CANDIDATE.value
            and m.score is not None
            and m.score < SCORE_THRESHOLDS["good"]
        ]
    )
    if low_score_count > 0:
        suggestions.append("部分回答仍偏简略，建议增加案例、结果和方法细节来提升说服力。")

    low_categories = [
        category_name
        for category_name, score in category_scores.items()
        if score < SCORE_THRESHOLDS["good"]
    ]
    for category_name in low_categories:
        normalized_name = category_name.replace("（题量较少，仅供参考）", "")
        if normalized_name in CATEGORY_SCORE_FEEDBACK:
            suggestions.append(CATEGORY_SCORE_FEEDBACK[normalized_name])

    return suggestions


class ReportService:
    """复盘报告服务类"""

    def __init__(self, db: Session):
        self.db = db

    def _get_effective_job_category(self, interview: Interview) -> str:
        if interview.job_id:
            job = (
                self.db.query(JobDescription)
                .filter(JobDescription.id == interview.job_id)
                .first()
            )
            job_category = _normalize_job_category(job.category) if job else None
            if job and job.category and job_category in SUPPORTED_JOB_CATEGORIES:
                return job_category

        interview_job_category = _normalize_job_category(interview.job_category)
        if (
            interview.job_category
            and interview_job_category in SUPPORTED_JOB_CATEGORIES
        ):
            return interview_job_category

        user = self.db.query(User).filter(User.id == interview.user_id).first()
        user_category = getattr(user, "category", None)
        return _normalize_job_category(str(user_category) if user_category else None)

    def get_report_data(
        self, interview_id: int, user_id: int
    ) -> Optional[Dict[str, Any]]:
        """
        获取复盘报告数据

        Args:
            interview_id: 面试ID
            user_id: 用户ID（用于权限验证）

        Returns:
            报告数据字典，如果面试不存在或无权限返回None
        """
        interview = (
            self.db.query(Interview).filter(Interview.id == interview_id).first()
        )

        if not interview:
            return None

        if interview.user_id != user_id:
            return None

        effective_job_category = self._get_effective_job_category(interview)

        # 获取面试消息
        messages = (
            self.db.query(InterviewMessage)
            .filter(InterviewMessage.interview_id == interview_id)
            .order_by(InterviewMessage.created_at.asc())
            .all()
        )

        # 计算评分
        score_data = calculate_skill_scores(messages, effective_job_category)

        # 生成建议
        suggestions = generate_suggestions(
            score_data["skill_scores"],
            score_data["category_scores"],
            messages,
            score_data["total_score"],
            effective_job_category,
        )

        # 构建面试详情
        interview_details = []
        for msg in messages:
            interview_details.append(
                {
                    "role": msg.role,
                    "content": msg.content,
                    "question_id": msg.question_id,
                    "parent_question_id": msg.parent_question_id,
                    "question_category": msg.question_category,
                    "score": msg.score,
                    "feedback": msg.feedback,
                    "is_follow_up": msg.is_follow_up,
                    "created_at": serialize_utc_datetime(msg.created_at),
                }
            )

        # 计算面试时长
        duration_minutes = 0
        if interview.started_at and interview.completed_at:
            duration_minutes = int(
                (interview.completed_at - interview.started_at).total_seconds() / 60
            )

        target_job = None
        if interview.job_id:
            job = (
                self.db.query(JobDescription)
                .filter(JobDescription.id == interview.job_id)
                .first()
            )
            if job:
                target_job = job.to_dict()

        match_summary = None
        if interview.match_id:
            match_result = (
                self.db.query(MatchResult)
                .filter(MatchResult.id == interview.match_id)
                .first()
            )
            if match_result:
                match_summary = {
                    "id": match_result.id,
                    "job_id": match_result.job_id,
                    "resume_id": match_result.resume_id,
                    "match_score": round(match_result.match_score, 1),
                    "skills_score": round(match_result.skills_score, 1)
                    if match_result.skills_score is not None
                    else None,
                    "experience_score": round(match_result.experience_score, 1)
                    if match_result.experience_score is not None
                    else None,
                    "education_score": round(match_result.education_score, 1)
                    if match_result.education_score is not None
                    else None,
                    "overall_score": round(match_result.overall_score, 1)
                    if match_result.overall_score is not None
                    else None,
                    "matched_required_skills": match_result.matched_required_skills,
                    "matched_preferred_skills": match_result.matched_preferred_skills,
                    "missing_required_skills": match_result.missing_required_skills,
                    "missing_preferred_skills": match_result.missing_preferred_skills,
                }

        return {
            "interview_id": interview_id,
            "user_id": user_id,
            "status": interview.status,
            "total_score": score_data["total_score"],
            "skill_scores": score_data["skill_scores"],
            "category_scores": score_data["category_scores"],
            "suggestions": suggestions,
            "answer_count": score_data["answer_count"],
            "evaluated_count": score_data["evaluated_count"],
            "follow_up_count": score_data["follow_up_count"],
            "score_distribution": score_data["score_distribution"],
            "duration_minutes": duration_minutes,
            "started_at": serialize_utc_datetime(interview.started_at),
            "completed_at": serialize_utc_datetime(interview.completed_at),
            "interview_details": interview_details,
            "target_job": target_job,
            "match_summary": match_summary,
        }

    def generate_pdf_report(
        self,
        interview_id: int,
        user_id: int,
        user_name: str = "候选人",
    ) -> Optional[bytes]:
        """
        生成PDF格式的复盘报告

        Args:
            interview_id: 面试ID
            user_id: 用户ID
            user_name: 用户姓名

        Returns:
            PDF文件字节流，如果失败返回None
        """
        report_data = self.get_report_data(interview_id, user_id)

        if not report_data:
            return None

        # 创建PDF缓冲区
        buffer = BytesIO()

        # 创建PDF文档
        doc = SimpleDocTemplate(
            buffer,
            pagesize=A4,
            rightMargin=20 * mm,
            leftMargin=20 * mm,
            topMargin=20 * mm,
            bottomMargin=20 * mm,
        )

        # 获取样式
        styles = getSampleStyleSheet()

        # 注册中文字体（使用系统默认字体）
        try:
            # 尝试注册常见中文字体
            pdfmetrics.registerFont(TTFont("SimSun", "simsun.ttc"))
            chinese_font = "SimSun"
        except:
            try:
                pdfmetrics.registerFont(TTFont("SimHei", "simhei.ttf"))
                chinese_font = "SimHei"
            except:
                chinese_font = "Helvetica"  # 回退到默认字体

        # 创建自定义样式
        title_style = ParagraphStyle(
            "CustomTitle",
            parent=styles["Heading1"],
            fontName=chinese_font,
            fontSize=24,
            spaceAfter=30,
            alignment=1,  # 居中
        )

        heading_style = ParagraphStyle(
            "CustomHeading",
            parent=styles["Heading2"],
            fontName=chinese_font,
            fontSize=14,
            spaceAfter=12,
            spaceBefore=12,
        )

        normal_style = ParagraphStyle(
            "CustomNormal",
            parent=styles["BodyText"],
            fontName=chinese_font,
            fontSize=10,
            spaceAfter=6,
        )

        # 构建PDF内容
        story = []

        # 标题
        story.append(Paragraph("面试复盘报告", title_style))
        story.append(Spacer(1, 20))

        # 基本信息
        story.append(Paragraph("一、基本信息", heading_style))
        basic_info = [
            ["候选人", user_name],
            ["面试编号", str(interview_id)],
            ["面试状态", report_data["status"]],
            ["开始时间", report_data["started_at"] or "-"],
            ["结束时间", report_data["completed_at"] or "-"],
            ["面试时长", f"{report_data['duration_minutes']} 分钟"],
        ]

        basic_table = Table(basic_info, colWidths=[40 * mm, 100 * mm])
        basic_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (0, -1), colors.lightgrey),
                    ("TEXTCOLOR", (0, 0), (-1, -1), colors.black),
                    ("ALIGN", (0, 0), (0, -1), "CENTER"),
                    ("ALIGN", (1, 0), (1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (-1, -1), chinese_font),
                    ("FONTSIZE", (0, 0), (-1, -1), 10),
                    ("GRID", (0, 0), (-1, -1), 1, colors.grey),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ]
            )
        )
        story.append(basic_table)
        story.append(Spacer(1, 20))

        # 总分
        story.append(Paragraph("二、综合评分", heading_style))
        total_score = report_data["total_score"]
        score_color = (
            colors.green
            if total_score >= 80
            else colors.orange
            if total_score >= 60
            else colors.red
        )

        score_data = [["综合得分", f"{total_score} 分"]]
        score_table = Table(score_data, colWidths=[40 * mm, 100 * mm])
        score_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (0, -1), colors.lightgrey),
                    ("BACKGROUND", (1, 0), (1, -1), score_color),
                    ("TEXTCOLOR", (1, 0), (1, -1), colors.white),
                    ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                    ("FONTNAME", (0, 0), (-1, -1), chinese_font),
                    ("FONTSIZE", (0, 0), (-1, -1), 12),
                    ("GRID", (0, 0), (-1, -1), 1, colors.grey),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ]
            )
        )
        story.append(score_table)
        story.append(Spacer(1, 20))

        # 真实统计
        story.append(Paragraph("三、真实统计", heading_style))
        distribution = report_data.get("score_distribution", {})
        skill_data = [
            ["追问次数", str(report_data.get("follow_up_count", 0))],
            ["高分回答", str(distribution.get("high", 0))],
            ["中分回答", str(distribution.get("medium", 0))],
            ["低分回答", str(distribution.get("low", 0))],
        ]

        skill_table = Table(skill_data, colWidths=[70 * mm, 70 * mm])
        skill_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.grey),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                    ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                    ("FONTNAME", (0, 0), (-1, -1), chinese_font),
                    ("FONTSIZE", (0, 0), (-1, -1), 10),
                    ("GRID", (0, 0), (-1, -1), 1, colors.grey),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ]
            )
        )
        story.append(skill_table)
        story.append(Spacer(1, 20))

        # 建议
        story.append(Paragraph("四、改进建议", heading_style))
        for i, suggestion in enumerate(report_data["suggestions"], 1):
            story.append(Paragraph(f"{i}. {suggestion}", normal_style))
        story.append(Spacer(1, 20))

        # 面试详情
        story.append(PageBreak())
        story.append(Paragraph("五、面试详情", heading_style))

        for detail in report_data["interview_details"]:
            role_display = {
                "candidate": "候选人",
                "interviewer": "面试官",
                "system": "系统",
            }.get(detail["role"], detail["role"])

            # 角色标签
            role_color = colors.blue if detail["role"] == "candidate" else colors.red
            story.append(
                Paragraph(
                    f"<b>[{role_display}]</b>"
                    + (" <i>(追问)</i>" if detail["is_follow_up"] else ""),
                    ParagraphStyle(
                        "RoleStyle",
                        parent=normal_style,
                        textColor=role_color,
                        fontSize=11,
                    ),
                )
            )

            # 内容
            story.append(Paragraph(detail["content"], normal_style))

            # 评分（仅候选人回答显示）
            if detail["role"] == "candidate" and detail["score"] is not None:
                story.append(
                    Paragraph(
                        f"<i>评分: {detail['score']} 分</i>",
                        ParagraphStyle(
                            "ScoreStyle",
                            parent=normal_style,
                            textColor=colors.green,
                            fontSize=9,
                        ),
                    )
                )

            # 反馈
            if detail.get("feedback"):
                story.append(
                    Paragraph(
                        f"<i>反馈: {detail['feedback']}</i>",
                        ParagraphStyle(
                            "FeedbackStyle",
                            parent=normal_style,
                            textColor=colors.grey,
                            fontSize=9,
                        ),
                    )
                )

            story.append(Spacer(1, 10))

        # 生成PDF
        doc.build(story)

        # 获取PDF字节流
        pdf_bytes = buffer.getvalue()
        buffer.close()

        return pdf_bytes
