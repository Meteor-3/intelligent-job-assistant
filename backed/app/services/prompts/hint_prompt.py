from typing import Any, Dict, Optional, Sequence


def build_hint_prompt(
    question_text: str,
    question_category: Optional[str] = None,
    question_tags: Optional[Sequence[str]] = None,
    job_context: Optional[Dict[str, Any]] = None,
) -> str:
    category_text = str(question_category or "").strip() or "未标注"
    tags = [str(tag).strip() for tag in (question_tags or []) if str(tag).strip()]
    tags_text = "、".join(tags[:5]) if tags else "无"

    context = job_context or {}
    job_title = str(context.get("title", "") or "").strip()
    job_category = str(context.get("category", "") or "").strip()
    required_skills = context.get("required_skills", []) or []
    skills = [str(skill).strip() for skill in required_skills[:3] if str(skill).strip()]
    skills_text = "、".join(skills) if skills else "无"

    return f"""你是一名面试答题提示助手。候选人遇到当前题目卡壳时，你只能提供思路方向，不给出答案。

硬性要求：
1. 提供思路方向，不给出答案；不要直接输出标准答案、结论或可背诵话术。
2. 引导用户从问题核心概念入手，再逐步展开到经验、步骤、权衡或案例。
3. 只输出纯文本，不要使用 Markdown、编号标题或额外解释。
4. 输出 1-3 句话，不超过 100 字。

题目：
{question_text}

题目分类：{category_text}
题目标签：{tags_text}

岗位上下文：
- 岗位名称：{job_title}
- 岗位类型：{job_category}
- 必需技能（最多3项）：{skills_text}
"""
