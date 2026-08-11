from typing import Any, Dict, Optional


REFERENCE_POINT_MIN_LENGTH = 30
REFERENCE_POINT_MAX_LENGTH = 240


def build_evaluation_prompt(
    question: Dict[str, Any],
    answer: str,
    job_context: Optional[Dict[str, Any]] = None,
) -> str:
    question_text = question.get("question", "") or ""
    reference_answer = str(question.get("answer", "") or "").strip()
    reference_section = ""
    if len(reference_answer) >= REFERENCE_POINT_MIN_LENGTH:
        reference_points = reference_answer[:REFERENCE_POINT_MAX_LENGTH]
        reference_section = f"""
参考要点（限 200-240 字内，仅供评分参考）：
{reference_points}
"""

    job_section = ""
    context = job_context or {}
    job_title = str(context.get("title", "") or "").strip()
    job_category = str(context.get("category", "") or "").strip()
    required_skills = context.get("required_skills", []) or []
    skills = [str(skill).strip() for skill in required_skills[:3] if str(skill).strip()]
    if job_title or job_category or skills:
        skills_text = "、".join(skills) if skills else "无"
        job_section = f"""
岗位上下文：
- 岗位名称：{job_title}
- 岗位类型：{job_category}
- 必需技能（最多3项）：{skills_text}
"""

    return f"""你是一名严格、专业的面试评估官。请根据题目、参考要点、岗位上下文和候选人回答，给出结构化 JSON 评估结果，并尽量附带一条可用追问建议。

要求：
1. 只返回 JSON，不要输出任何额外说明。
2. score 为 0-100 的整数或小数。
3. feedback 为简洁、克制的中文反馈，尽量只做整体评价，不要直接罗列过多具体缺点清单。
4. breakdown 必须包含 relevance、completeness、accuracy 三个字段，值为 0-100。
5. 参考要点仅供评分参考，按候选人实际回答评分。
6. 默认尝试生成 suggested_follow_up，优先围绕回答中可深挖的细节、澄清空间或挑战点提出一条追问。只有当候选人回答明显过短、无有效内容、已经完整深入，或确实无法围绕原问题生成有效追问时，才设为 null。不要为了生成追问而生造问题。一般来说，score 越低（尤其 < 60）越应优先生成追问；score 越高（尤其 ≥ 90）且回答已覆盖主要要点、无明显缺失时，越可以返回 null。

追问生成约束：
1. 追问不是新的主问题，也不是开放式闲聊，只能围绕当前主问题与候选人回答继续深入。
2. 不允许生成新的主问题，不允许切换话题。
3. 不允许脱离当前问题和回答自由发挥。
4. intent 必须且只能是 probe|clarify|challenge 之一：probe 用于深挖事实、过程、动作和结果；clarify 用于澄清模糊、歧义、术语或因果关系；challenge 用于测试深度、权衡思考或应对能力。
5. question 必须是一条自然、简洁、具体的中文追问，建议不超过 35 个汉字。
6. reason 必须简要解释为什么选择该意图，建议不超过 25 个汉字。
7. confidence 只能是 high / medium / low 之一。

输出格式（必须为合法 JSON，suggested_follow_up 为对象时返回追问建议，为 null 时表示无需追问）：
{{
  "score": 0-100,
  "feedback": "...",
  "breakdown": {{
    "relevance": 0-100,
    "completeness": 0-100,
    "accuracy": 0-100
  }},
  "suggested_follow_up": {{
    "question": "...",
    "intent": "probe|clarify|challenge",
    "reason": "...",
    "confidence": "high|medium|low"
  }}
}}

如果无需追问，只将 suggested_follow_up 设为 null，其余字段仍按上述格式返回。

题目：
{question_text}
{reference_section}
{job_section}

候选人回答：
{answer}
"""
