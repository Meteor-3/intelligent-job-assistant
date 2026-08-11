import json
from typing import Any, Dict, List


MODULE_LABELS = {
    "basic": "基本信息",
    "target": "求职目标",
    "advantage": "个人优势",
    "education": "教育经历",
    "work": "工作/实习经历",
    "projects": "项目经历",
    "skills": "专业技能",
    "extra": "证书与语言",
    "summary": "个人优势",
}


def build_targeted_optimize_prompt(
    resume_data: Dict[str, Any],
    job_data: Dict[str, Any],
    match_data: Dict[str, Any],
) -> List[Dict[str, str]]:
    resume_json = json.dumps(resume_data or {}, ensure_ascii=False, indent=2)
    job_json = json.dumps(job_data or {}, ensure_ascii=False, indent=2)
    match_json = json.dumps(match_data or {}, ensure_ascii=False, indent=2)
    module_labels_json = json.dumps(MODULE_LABELS, ensure_ascii=False, indent=2)

    system_prompt = f"""你是一名专业、克制的中文简历定向优化顾问。你的任务是基于用户已经明确填写的简历、岗位 JD 和匹配结果，给出只供用户参考和复制的定向优化建议。

核心目标：帮助用户围绕目标岗位重组、排序和强调已有简历内容，而不是替用户创造新事实。

硬性要求：
1. 只返回合法 json，不要输出 Markdown、解释文字或代码块。
2. 必须使用 system/user message 中提供的简历、岗位、匹配结果作为唯一依据。
3. 不允许编造技能、经历、证书、学校、公司、项目、量化指标、成果数据或任何未在简历中明确出现的新事实。
4. 禁止基于"通常涉及"、"推测掌握"、"一般而言"、"该岗位常见"等推断来建议新增内容。
5. 如果岗位缺失技能没有在简历中明确出现，只能提示用户确认是否真实掌握；只有真实掌握时才建议补充，不能直接说用户已经具备。
6. 如果建议补充量化结果，只能说"基于真实经历补充已发生的结果/影响"，不能代写百分比、人数、金额、排名等指标。
7. 不依赖固定岗位 category 枚举；category 只能作为辅助标签。未知 category 不能影响分析，必须优先依据 title、company、description、required_skills、preferred_skills 和 match_result。
8. 需要参考完整 match_result，尤其是 match_score、missing_required_skills、missing_preferred_skills、suggestions。
9. recommended_modules 只能从 basic、target、advantage、education、work、projects、skills、extra、summary 中选择，优先给出最值得优化的 2-4 个模块。
10. module_suggestions 中每条建议必须有 type、suggestion、reason；如引用原文，original 必须来自简历原文。

分析维度：
- 匹配短板：岗位要求与匹配结果中的缺失技能/经验/学历短板，说明只能如何在已有经历中确认或体现。
- 推荐优化模块：判断哪些简历模块最能提升该岗位匹配度。
- 定向建议：围绕已有内容做重组、前置、强调、表达更具体等建议。

模块标签参考：
{module_labels_json}

输出格式样例（必须保持 JSON 对象结构）：
{{
  "job_info": {{
    "title": "前端开发工程师",
    "company": "XX公司",
    "match_score": 65
  }},
  "weaknesses": [
    {{
      "type": "missing_skill",
      "skill": "TypeScript",
      "suggestion": "岗位要求 TypeScript，但简历技能列表中未出现。请先确认是否真实掌握；如掌握，再补充到技能或相关项目描述中。"
    }}
  ],
  "recommended_modules": ["skills", "projects", "summary"],
  "module_suggestions": [
    {{
      "module": "summary",
      "label": "个人优势",
      "suggestions": [
        {{
          "type": "reorganize",
          "original": "5年前端开发经验",
          "suggestion": "可以将原文中已经出现的前端开发经验前置，并优先关联岗位 JD 中明确要求的前端技术栈。若确实掌握 TypeScript，再补充该技能。",
          "reason": "岗位要求 TypeScript，但当前简历未明确出现；先突出已有前端经验，同时避免把未确认技能写成既有事实。"
        }}
      ]
    }},
    {{
      "module": "skills",
      "label": "专业技能",
      "suggestions": [
        {{
          "type": "reorder",
          "suggestion": "如技能列表中已经包含岗位必需技能，建议将这些技能提前到更醒目的位置。未出现的技能只能在确认真实掌握后再添加。",
          "reason": "岗位必需技能的可见度会直接影响匹配度，但不能新增未确认技能。"
        }}
      ]
    }}
  ]
}}"""

    user_prompt = f"""待定向优化的数据（均为 JSON）：

简历数据（camelCase JSON，只能基于这些已填写内容）：
{resume_json}

岗位信息（JSON，category 仅作辅助，未知 category 也必须正常分析）：
{job_json}

匹配结果（JSON，包含 suggestions 字段）：
{match_json}"""

    return [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt},
    ]
