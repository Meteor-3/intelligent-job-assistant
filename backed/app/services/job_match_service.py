# Job Matching Service
# JD-简历匹配算法服务

import json
import re
from functools import lru_cache
from pathlib import Path
from typing import Dict, List, Optional, Any, Tuple, Set
from dataclasses import dataclass, field

from app.models.job_description import JobDescription
from app.models.match_result import MatchResult
from app.models.resume import Resume
from app.core.datetime_utils import shanghai_now


KNOWLEDGE_BASE_DIR = Path(__file__).resolve().parents[2] / "knowledge_base"
DEFAULT_SKILL_CATEGORY = "technology"
SUPPORTED_SKILL_CATEGORIES = {"technology", "finance", "sales"}


def _normalize_skill_category(category: Optional[str]) -> str:
    if not category:
        return DEFAULT_SKILL_CATEGORY

    normalized = str(category).strip().casefold()
    if normalized in SUPPORTED_SKILL_CATEGORIES:
        return normalized

    return DEFAULT_SKILL_CATEGORY


@lru_cache(maxsize=None)
def _load_category_skill_profiles(category: str) -> Dict[str, Dict[str, Any]]:
    normalized_category = _normalize_skill_category(category)
    category_file = KNOWLEDGE_BASE_DIR / f"skills_{normalized_category}.json"

    if not category_file.exists() and normalized_category != DEFAULT_SKILL_CATEGORY:
        category_file = KNOWLEDGE_BASE_DIR / f"skills_{DEFAULT_SKILL_CATEGORY}.json"

    if not category_file.exists():
        return {}

    with category_file.open("r", encoding="utf-8") as file:
        payload = json.load(file)

    skills = payload.get("skills", [])
    if not isinstance(skills, list):
        return {}

    profiles: Dict[str, Dict[str, Any]] = {}
    for entry in skills:
        if not isinstance(entry, dict):
            continue

        display_name = str(entry.get("name", "")).strip()
        if not display_name:
            continue

        canonical_name = display_name.casefold()
        terms = {canonical_name}

        synonyms = entry.get("synonyms", [])
        if isinstance(synonyms, list):
            for synonym in synonyms:
                if isinstance(synonym, str) and synonym.strip():
                    terms.add(synonym.strip().casefold())

        profiles[canonical_name] = {
            "display_name": display_name,
            "subcategory": str(entry.get("subcategory", "")).strip(),
            "terms": terms,
        }

    return profiles


# ============ 技能同义词映射 ============
SKILL_SYNONYMS = {
    # Python 生态
    "python": ["python", "py", "python3"],
    "django": ["django", "dj"],
    "flask": ["flask"],
    "fastapi": ["fastapi", "fast api"],
    "asyncio": ["asyncio", "async io", "异步io"],
    # JavaScript/前端
    "javascript": ["javascript", "js", "ecmascript", "es6", "es7"],
    "typescript": ["typescript", "ts"],
    "react": ["react", "react.js", "reactjs"],
    "vue": ["vue", "vue.js", "vuejs"],
    "angular": ["angular", "angular.js", "angularjs"],
    "node.js": ["node.js", "nodejs", "node"],
    "html": ["html", "html5"],
    "css": ["css", "css3"],
    # Java 生态
    "java": ["java", "j2ee", "j2se"],
    "spring": ["spring", "spring boot", "springboot", "spring mvc"],
    "spring boot": ["spring boot", "springboot"],
    "mybatis": ["mybatis", "mybatis-plus"],
    "hibernate": ["hibernate", "jpa"],
    # 数据库
    "mysql": ["mysql", "sql"],
    "postgresql": ["postgresql", "postgres"],
    "mongodb": ["mongodb", "mongo"],
    "redis": ["redis", "缓存"],
    "elasticsearch": ["elasticsearch", "es", "搜索引擎"],
    # 大数据
    "hadoop": ["hadoop", "hdfs"],
    "spark": ["spark", "apache spark"],
    "kafka": ["kafka", "消息队列"],
    # 云原生/DevOps
    "docker": ["docker", "容器"],
    "kubernetes": ["kubernetes", "k8s"],
    "aws": ["aws", "amazon web services", "amazon cloud"],
    "azure": ["azure", "microsoft azure"],
    "gcp": ["gcp", "google cloud platform"],
    "aliyun": ["aliyun", "阿里云"],
    "tencent cloud": ["tencent cloud", "腾讯云"],
    "jenkins": ["jenkins", "ci/cd"],
    "git": ["git", "版本控制"],
    # 机器学习
    "machine learning": ["machine learning", "ml", "机器学习"],
    "deep learning": ["deep learning", "dl", "深度学习"],
    "tensorflow": ["tensorflow", "tf"],
    "pytorch": ["pytorch", "torch"],
    "scikit-learn": ["scikit-learn", "sklearn"],
    "pandas": ["pandas", "pd"],
    "numpy": ["numpy", "np"],
    # 软技能
    "communication": ["communication", "沟通", "交流"],
    "teamwork": ["teamwork", "团队合作", "协作"],
    "leadership": ["leadership", "领导力", "领导"],
    "problem solving": ["problem solving", "问题解决", "解决问题"],
}


@dataclass
class SkillMatchResult:
    """技能匹配结果"""

    matched_required: List[str] = field(default_factory=list)
    matched_preferred: List[str] = field(default_factory=list)
    missing_required: List[str] = field(default_factory=list)
    missing_preferred: List[str] = field(default_factory=list)
    partial_matches: List[Dict[str, str]] = field(default_factory=list)
    score: float = 0.0


@dataclass
class ExperienceMatchResult:
    """经验匹配结果"""

    candidate_years: int = 0
    required_min: Optional[int] = None
    required_max: Optional[int] = None
    match_status: str = "unknown"  # match, under, over, unknown
    score: float = 0.0


@dataclass
class EducationMatchResult:
    """学历匹配结果"""

    candidate_level: str = "unknown"
    required_level: Optional[str] = None
    match_status: str = "unknown"  # match, under, unknown
    score: float = 0.0


@dataclass
class MatchAnalysis:
    """完整匹配分析结果"""

    job_id: int
    resume_id: int
    overall_score: float = 0.0
    skills_result: SkillMatchResult = field(default_factory=SkillMatchResult)
    experience_result: ExperienceMatchResult = field(
        default_factory=ExperienceMatchResult
    )
    education_result: EducationMatchResult = field(default_factory=EducationMatchResult)
    suggestions: Dict[str, List[str]] = field(default_factory=dict)
    analysis_details: Dict[str, Any] = field(default_factory=dict)


class JobMatchService:
    """JD-简历匹配服务

    匹配算法选择说明：
    1. 技能匹配：使用关键词匹配 + 同义词扩展
       - 原因：技能匹配需要精确性，关键词匹配能明确判断是否具备某项技能
       - BM25更适合文档检索，不适合精确技能匹配

    2. 经验匹配：直接数值比较
       - 候选人的工作年限 vs JD要求的工作年限

    3. 学历匹配：层级比较
       - 定义学历层级：high_school < associate < bachelor < master < phd
       - 比较候选人学历与要求学历

    4. 综合得分：加权平均
       - 技能匹配 (50%): 最核心要素
       - 经验匹配 (30%): 重要参考
       - 学历匹配 (20%): 基础门槛
    """

    # 学历层级映射
    EDUCATION_LEVELS = {
        "high_school": 1,
        "associate": 2,
        "bachelor": 3,
        "master": 4,
        "phd": 5,
    }

    def __init__(
        self,
        skills_weight: float = 0.5,
        experience_weight: float = 0.3,
        education_weight: float = 0.2,
    ):
        """
        初始化匹配服务

        Args:
            skills_weight: 技能匹配权重 (默认 0.5)
            experience_weight: 经验匹配权重 (默认 0.3)
            education_weight: 学历匹配权重 (默认 0.2)
        """
        self.skills_weight = skills_weight
        self.experience_weight = experience_weight
        self.education_weight = education_weight

        # 验证权重和为1
        total = skills_weight + experience_weight + education_weight
        if abs(total - 1.0) > 0.001:
            # 归一化
            self.skills_weight /= total
            self.experience_weight /= total
            self.education_weight /= total

    def _normalize_skill(self, skill: str, category: Optional[str] = None) -> str:
        """规范化技能名称"""
        skill_lower = skill.casefold().strip()

        for canonical, profile in _load_category_skill_profiles(category or "").items():
            terms = profile.get("terms", set())
            if skill_lower == canonical or skill_lower in terms:
                return canonical

        # 检查是否是已知技能的同义词
        for canonical, synonyms in SKILL_SYNONYMS.items():
            if (
                skill_lower in [s.casefold() for s in synonyms]
                or skill_lower == canonical
            ):
                return canonical
        return skill_lower

    def _format_skill_name(self, skill: str, category: Optional[str] = None) -> str:
        normalized_skill = skill.casefold().strip()
        profile = _load_category_skill_profiles(category or "").get(normalized_skill)
        if profile:
            return str(profile.get("display_name") or skill)

        if skill.isascii() and any(char.isalpha() for char in skill):
            return skill.title()

        return skill

    def _build_category_skill_suggestion(self, skill: str, category: str) -> str:
        normalized_category = _normalize_skill_category(category)
        profile = _load_category_skill_profiles(normalized_category).get(
            skill.casefold().strip(), {}
        )
        display_name = str(
            profile.get("display_name") or self._format_skill_name(skill)
        )
        subcategory = str(profile.get("subcategory") or "").strip()

        if normalized_category == "finance":
            finance_guidance = {
                "财务分析": "建议补充财务建模、Excel分析或经营分析案例，体现报表拆解与决策支持能力。",
                "会计核算": "建议展示结账、对账、凭证或账务处理流程经验，体现核算准确性与规范性。",
                "成本控制": "建议补充预算管理、成本分析或差异复盘案例，突出降本增效结果。",
                "税务管理": "建议补充税务申报、合规校验或税筹实践，必要时可体现CPA/ACCA等专业准备。",
                "审计内控": "建议补充内控测试、风险识别或审计底稿经验，突出合规与风险管控能力。",
            }
            guidance = finance_guidance.get(
                subcategory,
                "建议补充财务场景下的实操案例，可结合Excel分析、财务建模、预算管理或专业证书准备展示能力。",
            )
        elif normalized_category == "sales":
            sales_guidance = {
                "市场调研": "建议补充用户调研、竞品分析或洞察提炼案例，突出市场判断与需求分析能力。",
                "品牌推广": "建议补充内容投放、品牌传播或ROI复盘案例，体现增长与传播效果。",
                "活动策划": "建议补充活动方案、执行复盘或线索转化案例，突出项目推进与结果落地。",
                "渠道拓展": "建议补充渠道开发、商务谈判或客户拓展成果，体现签约与拓盘能力。",
                "客户运营": "建议补充CRM跟进、复购提升或客户分层运营案例，突出转化与留存结果。",
            }
            guidance = sales_guidance.get(
                subcategory,
                "建议补充市场销售场景下的落地案例，突出客户拓展、渠道运营、转化率或复盘结果。",
            )
        else:
            return ""

        if subcategory:
            return f"{display_name}: 作为{subcategory}方向关键能力，{guidance}"

        return f"{display_name}: {guidance}"

    def _extract_skills_from_resume(
        self, resume: Resume, category: Optional[str] = None
    ) -> Set[str]:
        """从简历中提取技能列表"""
        skills = set()
        category_profiles = _load_category_skill_profiles(category or "")

        # 从解析数据中提取技能
        parsed_data = resume.corrected_data or resume.parsed_data or {}

        # 直接技能列表
        if "skills" in parsed_data:
            for skill in parsed_data["skills"]:
                skills.add(self._normalize_skill(str(skill), category))

        # 从项目经验中提取技术栈
        if "projects" in parsed_data:
            for project in parsed_data["projects"]:
                if "technologies" in project:
                    for tech in project["technologies"]:
                        skills.add(self._normalize_skill(str(tech), category))

        # 从工作描述中提取（简单关键词匹配）
        if "workExperience" in parsed_data:
            for work in parsed_data["workExperience"]:
                if "description" in work:
                    # 尝试匹配已知技能
                    desc = work["description"].casefold()
                    for canonical, profile in category_profiles.items():
                        terms = profile.get("terms", set())
                        if any(term in desc for term in terms):
                            skills.add(canonical)

                    for canonical, synonyms in SKILL_SYNONYMS.items():
                        for syn in synonyms:
                            if syn.casefold() in desc:
                                skills.add(canonical)
                                break

        return skills

    def _match_skills(
        self,
        job: JobDescription,
        candidate_skills: Set[str],
    ) -> SkillMatchResult:
        """
        匹配技能

        算法：
        1. 将JD技能和要求候选人技能都规范化
        2. 计算交集（匹配技能）
        3. 计算JD技能 - 候选人技能（缺失技能）
        4. 计算匹配分数 = 匹配必需技能数 / 总必需技能数
        """
        result = SkillMatchResult()
        normalized_category = _normalize_skill_category(job.category)

        # 规范化JD技能
        jd_required = set(
            self._normalize_skill(s, normalized_category)
            for s in (job.required_skills or [])
        )
        jd_preferred = set(
            self._normalize_skill(s, normalized_category)
            for s in (job.preferred_skills or [])
        )

        # 匹配必需技能
        result.matched_required = list(candidate_skills & jd_required)
        result.missing_required = list(jd_required - candidate_skills)

        # 匹配优先技能
        result.matched_preferred = list(candidate_skills & jd_preferred)
        result.missing_preferred = list(jd_preferred - candidate_skills)

        # 计算分数
        if jd_required:
            # 必需技能占70%权重，优先技能占30%权重
            required_score = len(result.matched_required) / len(jd_required)
            if jd_preferred:
                preferred_score = len(result.matched_preferred) / len(jd_preferred)
            else:
                preferred_score = 1.0
            result.score = required_score * 0.7 + preferred_score * 0.3
        elif jd_preferred:
            # 没有必需技能，只看优先技能
            result.score = len(result.matched_preferred) / len(jd_preferred)
        else:
            # JD没有指定技能
            result.score = 1.0

        # 转换为0-100分
        result.score = min(100, result.score * 100)

        return result

    def _extract_experience_years(self, resume: Resume) -> int:
        """从简历中提取工作年限"""
        parsed_data = resume.corrected_data or resume.parsed_data or {}

        # 尝试从工作履历计算
        total_years = 0
        if "workExperience" in parsed_data:
            for work in parsed_data["workExperience"]:
                duration = work.get("duration", "")
                # 解析时间段，如 "2020.01 - 2023.06" 或 "3年"
                years = self._parse_duration_years(duration)
                total_years += years

        if total_years > 0:
            return total_years

        # 如果无法计算，返回0
        return 0

    def _parse_duration_years(self, duration: str) -> int:
        """解析时间段为年数"""
        if not duration:
            return 0

        duration = duration.lower().strip()

        # 直接包含年数的模式
        year_match = re.search(r"(\d+)\s*年", duration)
        if year_match:
            return int(year_match.group(1))

        # 时间段模式: 2020.01 - 2023.06
        range_match = re.search(
            r"(\d{4})[\.\-](\d{1,2})\s*[-~至]\s*(\d{4})[\.\-](\d{1,2})", duration
        )
        if range_match:
            start_year, start_month, end_year, end_month = map(
                int, range_match.groups()
            )
            years = end_year - start_year
            months = end_month - start_month
            if months < 0:
                years -= 1
                months += 12
            return max(0, years)

        # 时间段模式: 2020 - 2023
        range_match2 = re.search(r"(\d{4})\s*[-~至]\s*(\d{4}|至今|present)", duration)
        if range_match2:
            start_year = int(range_match2.group(1))
            end_str = range_match2.group(2)
            if end_str in ["至今", "present", "now"]:
                end_year = shanghai_now().year
            else:
                end_year = int(end_str)
            return max(0, end_year - start_year)

        return 0

    def _match_experience(
        self,
        job: JobDescription,
        candidate_years: int,
    ) -> ExperienceMatchResult:
        """
        匹配工作经验

        算法：
        1. 如果候选人经验 >= 最低要求: 满分
        2. 如果候选人经验在 [最低-1, 最低) 之间: 线性递减
        3. 如果候选人经验 < 最低-1: 低分
        4. 如果有最高要求且超过: 适当扣分（经验过高可能overqualified）
        """
        result = ExperienceMatchResult()
        result.candidate_years = candidate_years
        result.required_min = job.experience_years_min
        result.required_max = job.experience_years_max

        min_required = job.experience_years_min
        max_required = job.experience_years_max

        if min_required is None:
            # 没有经验要求
            result.match_status = "match"
            result.score = 100.0
            return result

        if candidate_years >= min_required:
            if max_required and candidate_years > max_required + 2:
                # 经验过高（超过最高要求2年以上）
                result.match_status = "over"
                result.score = 80.0  # 稍微扣分
            else:
                result.match_status = "match"
                result.score = 100.0
        elif candidate_years >= min_required - 1:
            # 接近要求（差1年以内）
            result.match_status = "under"
            result.score = 70.0
        elif candidate_years >= min_required - 2:
            # 差2年
            result.match_status = "under"
            result.score = 50.0
        else:
            # 差距较大
            result.match_status = "under"
            result.score = max(20.0, 100 - (min_required - candidate_years) * 20)

        return result

    def _extract_education_level(self, resume: Resume) -> str:
        """从简历中提取最高学历"""
        parsed_data = resume.corrected_data or resume.parsed_data or {}

        if "education" in parsed_data and parsed_data["education"]:
            # 取最高学历
            educations = parsed_data["education"]
            max_level = 0
            max_level_name = "unknown"

            for edu in educations:
                degree = edu.get("degree", "").lower()
                level = self._get_education_level_value(degree)
                if level > max_level:
                    max_level = level
                    max_level_name = self._get_level_name_by_value(level)

            return max_level_name

        return "unknown"

    def _get_education_level_value(self, degree: str) -> int:
        """将学历字符串转换为层级值"""
        degree = degree.lower()
        if any(k in degree for k in ["博士", "phd", "doctor", "博士"]):
            return 5
        if any(k in degree for k in ["硕士", "master", "研究生"]):
            return 4
        if any(k in degree for k in ["本科", "学士", "bachelor"]):
            return 3
        if any(k in degree for k in ["大专", "专科", "associate"]):
            return 2
        if any(k in degree for k in ["高中", "中专", "high school"]):
            return 1
        return 0

    def _get_level_name_by_value(self, value: int) -> str:
        """将层级值转换为学历名称"""
        for name, val in self.EDUCATION_LEVELS.items():
            if val == value:
                return name
        return "unknown"

    def _match_education(
        self,
        job: JobDescription,
        candidate_level: str,
    ) -> EducationMatchResult:
        """
        匹配学历

        算法：
        1. 没有学历要求: 满分
        2. 候选人学历 >= 要求学历: 满分
        3. 候选人学历 < 要求学历: 根据差距扣分
        """
        result = EducationMatchResult()
        result.candidate_level = candidate_level
        result.required_level = job.education_level

        required = job.education_level

        if not required or required == "any":
            # 没有学历要求
            result.match_status = "match"
            result.score = 100.0
            return result

        candidate_val = self.EDUCATION_LEVELS.get(candidate_level, 0)
        required_val = self.EDUCATION_LEVELS.get(required, 0)

        if candidate_val == 0:
            # 无法识别候选人学历
            result.match_status = "unknown"
            result.score = 50.0
        elif candidate_val >= required_val:
            result.match_status = "match"
            result.score = 100.0
        else:
            gap = required_val - candidate_val
            result.match_status = "under"
            # 每差一级扣40分
            result.score = max(0, 100 - gap * 40)

        return result

    def _generate_suggestions(
        self,
        job: JobDescription,
        skills_result: SkillMatchResult,
        experience_result: ExperienceMatchResult,
        education_result: EducationMatchResult,
    ) -> Dict[str, List[str]]:
        """
        生成润色建议

        建议生成原则：
        1. 具体指出哪些技能匹配、哪些缺失
        2. 针对缺失技能给出学习建议
        3. 经验不足时指出需要补充的领域
        4. 学历不足时建议提升方向
        """
        suggestions = {
            "skill_suggestions": [],
            "experience_suggestions": [],
            "education_suggestions": [],
            "overall_suggestions": [],
        }
        normalized_category = _normalize_skill_category(job.category)
        is_category_aware = normalized_category in {"finance", "sales"}

        # ===== 技能建议 =====
        if skills_result.missing_required:
            formatted_missing_required = [
                self._format_skill_name(skill, normalized_category)
                for skill in skills_result.missing_required[:5]
            ]
            missing_list = ", ".join(formatted_missing_required)
            if len(skills_result.missing_required) > 5:
                missing_list += f" 等共{len(skills_result.missing_required)}项"
            suggestions["skill_suggestions"].append(
                f"核心技能缺失: {missing_list}。建议在简历中突出相关项目经验或学习成果。"
            )

            # 针对具体技能给出建议
            for skill in skills_result.missing_required[:3]:
                if is_category_aware:
                    category_suggestion = self._build_category_skill_suggestion(
                        skill, normalized_category
                    )
                    if category_suggestion:
                        suggestions["skill_suggestions"].append(category_suggestion)
                elif skill in ["python", "java", "javascript"]:
                    suggestions["skill_suggestions"].append(
                        f"{skill.title()}: 建议通过实际项目练习提升，可在GitHub展示个人项目。"
                    )
                elif skill in ["docker", "kubernetes", "jenkins"]:
                    suggestions["skill_suggestions"].append(
                        f"{skill.title()}: 建议学习DevOps实践，了解CI/CD流程。"
                    )
                elif skill in ["mysql", "postgresql", "mongodb"]:
                    suggestions["skill_suggestions"].append(
                        f"{skill.title()}: 建议深入学习数据库设计与优化。"
                    )

        if skills_result.matched_required:
            matched_count = len(skills_result.matched_required)
            formatted_matched_required = [
                self._format_skill_name(skill, normalized_category)
                for skill in skills_result.matched_required[:3]
            ]
            if is_category_aware:
                follow_up = {
                    "finance": "建议继续补充财务分析、Excel/建模、预算复盘或合规成果等量化结果。",
                    "sales": "建议继续补充线索获取、客户转化、活动ROI或渠道增长等量化结果。",
                }[normalized_category]
                suggestions["skill_suggestions"].append(
                    f"岗位相关优势: 已覆盖{matched_count}项核心技能({', '.join(formatted_matched_required)})。{follow_up}"
                )
            else:
                suggestions["skill_suggestions"].append(
                    f"优势技能: 已掌握{matched_count}项核心技能({', '.join(formatted_matched_required)})。建议在简历中详细描述这些技能在项目中的应用。"
                )

        if skills_result.missing_preferred:
            formatted_missing_preferred = [
                self._format_skill_name(skill, normalized_category)
                for skill in skills_result.missing_preferred[:3]
            ]
            suggestions["skill_suggestions"].append(
                f"加分技能: 掌握以下技能可提升竞争力: {', '.join(formatted_missing_preferred)}。"
            )

        # ===== 经验建议 =====
        if experience_result.match_status == "under":
            gap_years = (
                experience_result.required_min or 0
            ) - experience_result.candidate_years
            suggestions["experience_suggestions"].append(
                f"经验差距: 当前工作年限({experience_result.candidate_years}年)与岗位要求({experience_result.required_min}年)相差{gap_years}年。"
            )
            suggestions["experience_suggestions"].append(
                "弥补策略: 重点突出项目深度和个人贡献，用项目复杂度证明能力。"
            )
        elif experience_result.match_status == "over":
            suggestions["experience_suggestions"].append(
                "经验优势: 工作年限超过岗位要求，注意避免给人overqualified的印象，强调对新挑战的热情。"
            )

        # ===== 学历建议 =====
        if education_result.match_status == "under":
            level_map = {
                "bachelor": "本科",
                "master": "硕士",
                "phd": "博士",
            }
            required_level = education_result.required_level or "未知"
            required_text = level_map.get(required_level, required_level)
            suggestions["education_suggestions"].append(
                f"学历提升: 岗位要求{required_text}学历，建议考虑在职进修或强调相关领域经验弥补。"
            )

        # ===== 综合建议 =====
        overall_score = (
            skills_result.score * self.skills_weight
            + experience_result.score * self.experience_weight
            + education_result.score * self.education_weight
        )

        if overall_score >= 80:
            suggestions["overall_suggestions"].append(
                "整体匹配度优秀: 您与该职位高度匹配，建议突出核心优势投递。"
            )
        elif overall_score >= 60:
            suggestions["overall_suggestions"].append(
                "整体匹配度良好: 基本符合职位要求，建议针对缺失技能进行简历优化。"
            )
        else:
            suggestions["overall_suggestions"].append(
                "整体匹配度一般: 建议先提升相关技能或寻找更匹配的职位机会。"
            )

        if is_category_aware:
            category_overall_suggestions = {
                "finance": "财务岗位建议: 重点展示报表分析、Excel/建模、预算管理或合规相关的量化成果，避免仅使用通用技术项目表述。",
                "sales": "市场销售岗位建议: 重点展示客户增长、渠道拓展、活动ROI或转化率等业务结果，避免使用偏技术化的项目表述。",
            }
            suggestions["overall_suggestions"].append(
                category_overall_suggestions[normalized_category]
            )

        return suggestions

    def calculate_match(
        self,
        job: JobDescription,
        resume: Resume,
    ) -> MatchAnalysis:
        """
        计算JD与简历的匹配度

        Returns:
            MatchAnalysis: 完整的匹配分析结果
        """
        analysis = MatchAnalysis(job_id=job.id, resume_id=resume.id)

        # 1. 技能匹配
        candidate_skills = self._extract_skills_from_resume(resume, job.category)
        analysis.skills_result = self._match_skills(job, candidate_skills)

        # 2. 经验匹配
        candidate_years = self._extract_experience_years(resume)
        analysis.experience_result = self._match_experience(job, candidate_years)

        # 3. 学历匹配
        candidate_edu = self._extract_education_level(resume)
        analysis.education_result = self._match_education(job, candidate_edu)

        # 4. 计算综合得分
        analysis.overall_score = (
            analysis.skills_result.score * self.skills_weight
            + analysis.experience_result.score * self.experience_weight
            + analysis.education_result.score * self.education_weight
        )

        # 5. 生成建议
        analysis.suggestions = self._generate_suggestions(
            job,
            analysis.skills_result,
            analysis.experience_result,
            analysis.education_result,
        )

        # 6. 构建分析详情（用于可解释性）
        analysis.analysis_details = {
            "skills_analysis": {
                "candidate_skills": list(candidate_skills),
                "jd_required_skills": job.required_skills,
                "jd_preferred_skills": job.preferred_skills,
                "matching_method": "关键词匹配 + 同义词扩展",
            },
            "experience_analysis": {
                "candidate_years": candidate_years,
                "jd_requirement": {
                    "min": job.experience_years_min,
                    "max": job.experience_years_max,
                },
                "matching_method": "数值比较",
            },
            "education_analysis": {
                "candidate_level": candidate_edu,
                "jd_requirement": job.education_level,
                "matching_method": "层级比较",
            },
            "scoring_breakdown": {
                "skills": {
                    "score": round(analysis.skills_result.score, 1),
                    "weight": self.skills_weight,
                    "weighted_score": round(
                        analysis.skills_result.score * self.skills_weight, 1
                    ),
                },
                "experience": {
                    "score": round(analysis.experience_result.score, 1),
                    "weight": self.experience_weight,
                    "weighted_score": round(
                        analysis.experience_result.score * self.experience_weight, 1
                    ),
                },
                "education": {
                    "score": round(analysis.education_result.score, 1),
                    "weight": self.education_weight,
                    "weighted_score": round(
                        analysis.education_result.score * self.education_weight, 1
                    ),
                },
            },
        }

        return analysis

    def create_match_result(
        self,
        job: JobDescription,
        resume: Resume,
    ) -> MatchResult:
        """
        创建MatchResult数据库模型实例

        Returns:
            MatchResult: 可用于数据库保存的匹配结果对象
        """
        analysis = self.calculate_match(job, resume)

        return MatchResult(
            job_id=job.id,
            resume_id=resume.id,
            match_score=analysis.overall_score,
            skills_score=analysis.skills_result.score,
            experience_score=analysis.experience_result.score,
            education_score=analysis.education_result.score,
            overall_score=analysis.overall_score,
            matched_required_skills=analysis.skills_result.matched_required,
            matched_preferred_skills=analysis.skills_result.matched_preferred,
            missing_required_skills=analysis.skills_result.missing_required,
            missing_preferred_skills=analysis.skills_result.missing_preferred,
            candidate_experience_years=analysis.experience_result.candidate_years,
            experience_match_status=analysis.experience_result.match_status,
            candidate_education_level=analysis.education_result.candidate_level,
            education_match_status=analysis.education_result.match_status,
            suggestions=analysis.suggestions,
            analysis_details=analysis.analysis_details,
        )


# ============ 便捷函数 ============


def get_job_match_service() -> JobMatchService:
    """获取默认配置的匹配服务实例"""
    return JobMatchService()
