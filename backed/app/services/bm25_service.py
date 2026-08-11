# BM25 Service
# BM25算法实现 - 用于面试题库检索

import json
import math
import re
from collections import Counter
from typing import List, Dict, Optional
from pathlib import Path


class BM25:
    """BM25算法实现类"""

    def __init__(
        self,
        k1: float = 1.5,
        b: float = 0.75,
        min_keyword_length: int = 2,
        stopwords: Optional[set] = None,
    ):
        """
        初始化BM25模型

        Args:
            k1: 词频饱和参数，控制词频影响程度
            b: 文档长度归一化参数
            min_keyword_length: 最小关键词长度
            stopwords: 停用词集合
        """
        self.k1 = k1
        self.b = b
        self.min_keyword_length = min_keyword_length
        self.stopwords = stopwords or self._default_stopwords()

        # 文档相关数据
        self.documents: List[str] = []
        self.doc_ids: List[int] = []
        self.doc_lengths: List[int] = []
        self.avg_doc_length: float = 0.0
        self.doc_count: int = 0

        # 词项相关数据
        self.doc_freq: Dict[str, int] = {}  # 词项出现在多少文档中
        self.idf: Dict[str, float] = {}  # 逆文档频率
        self.corpus_size: int = 0

        # 预计算
        self._initialized = False

    def _default_stopwords(self) -> set:
        """获取中文停用词"""
        return {
            "的",
            "了",
            "在",
            "是",
            "我",
            "有",
            "和",
            "就",
            "不",
            "人",
            "都",
            "一",
            "一个",
            "上",
            "也",
            "很",
            "到",
            "说",
            "要",
            "去",
            "你",
            "会",
            "着",
            "没有",
            "看",
            "好",
            "自己",
            "这",
            "什么",
            "为",
            "之",
            "与",
            "以",
            "而",
            "但",
            "或",
            "如",
            "所",
            "其",
            "等",
            "可",
            "中",
            "对",
            "于",
            "从",
            "将",
            "把",
            "被",
            "用",
            "由",
            "及",
            "向",
            "如",
            "等",
            "能",
            "而",
            "且",
            "还",
            "则",
            "已",
            "之",
            "所以",
            "因为",
            "但是",
            "如果",
            "虽然",
            "可以",
            "这个",
            "那个",
            "哪些",
            "哪个",
            "每",
            "各",
            "某",
            "一些",
            "一些",
            "因为",
            "所以",
            "因此",
            "然后",
            "并且",
            "或者",
            "还是",
        }

    def _tokenize(self, text: str) -> List[str]:
        """
        分词处理

        Args:
            text: 输入文本

        Returns:
            分词后的词列表
        """
        # 简单中文分词：按标点和空格分割
        # 实际项目中可使用jieba等分词库
        text = text.lower()

        # 移除特殊字符，保留中文、英文、数字
        text = re.sub(r"[^\w\s\u4e00-\u9fff]", " ", text)

        # 分割并过滤
        tokens = text.split()

        # 过滤停用词和短词
        tokens = [
            t
            for t in tokens
            if t not in self.stopwords and len(t) >= self.min_keyword_length
        ]

        return tokens

    def _calculate_idf(self) -> Dict[str, float]:
        """
        计算IDF值

        Returns:
            词项IDF字典
        """
        idf = {}
        for term, df in self.doc_freq.items():
            # IDF公式：log((N - df + 0.5) / (df + 0.5) + 1)
            # 使用平滑版本避免除零
            idf[term] = math.log((self.corpus_size - df + 0.5) / (df + 0.5) + 1)
        return idf

    def fit(self, documents: List[Dict], text_field: str = "question") -> None:
        """
        加载文档并构建索引

        Args:
            documents: 文档列表，每项为包含id和text_field的字典
            text_field: 用于检索的文本字段名
        """
        self.documents = []
        self.doc_ids = []
        self.doc_lengths = []
        self.doc_freq = Counter()

        for doc in documents:
            doc_id = doc.get("id", 0)
            text = doc.get(text_field, "") + " " + doc.get("answer", "")

            tokens = self._tokenize(text)

            self.doc_ids.append(doc_id)
            self.documents.append(text)
            self.doc_lengths.append(len(tokens))

            # 更新文档频率
            unique_tokens = set(tokens)
            self.doc_freq.update(unique_tokens)

        self.corpus_size = len(documents)
        self.doc_count = len(documents)
        self.avg_doc_length = sum(self.doc_lengths) / max(self.corpus_size, 1)

        # 计算IDF
        self.idf = self._calculate_idf()
        self._initialized = True

    def get_scores(self, query: str) -> List[float]:
        """
        获取查询与所有文档的BM25相似度分数

        Args:
            query: 查询文本

        Returns:
            文档分数列表
        """
        if not self._initialized:
            return []

        query_tokens = self._tokenize(query)
        scores = []

        for idx, doc in enumerate(self.documents):
            doc_tokens = self._tokenize(doc)
            doc_len = self.doc_lengths[idx]
            doc_tf = Counter(doc_tokens)

            score = 0.0
            for term in query_tokens:
                if term in doc_tf:
                    tf = doc_tf[term]
                    idf = self.idf.get(term, 0)

                    # BM25公式
                    numerator = tf * (self.k1 + 1)
                    denominator = tf + self.k1 * (
                        1 - self.b + self.b * doc_len / self.avg_doc_length
                    )
                    score += idf * numerator / denominator

            scores.append(score)

        return scores

    def search(self, query: str, top_k: int = 10) -> List[Dict]:
        """
        搜索最相关的文档

        Args:
            query: 查询文本
            top_k: 返回结果数量

        Returns:
            包含id和score的列表，按分数降序排列
        """
        scores = self.get_scores(query)

        # 组合doc_id和score
        results = list(zip(self.doc_ids, scores))

        # 按分数降序排序
        results.sort(key=lambda x: x[1], reverse=True)

        # 返回top_k结果
        return [
            {"id": doc_id, "score": round(score, 4)}
            for doc_id, score in results[:top_k]
            if score > 0
        ]


class KeywordExpander:
    """关键词扩展器 - 基于同义词和领域知识扩展查询

    支持多岗位簇关键词扩展：
    - technology: 技术开发
    - finance: 财务会计
    - sales: 市场销售

    采用 common + category-specific 叠加加载策略
    """

    def __init__(self):
        # 通用同义词映射（跨岗位共享）
        self.common_synonyms: Dict[str, List[str]] = {
            # 通用词汇
            "分析": ["analysis", "解析", "研究"],
            "管理": ["management", "administration", "管控"],
            "开发": ["development", "developing", "研发"],
            "设计": ["design", "规划", "策划"],
            "测试": ["testing", "test", "验证"],
            "优化": ["optimization", "improvement", "提升"],
            "评估": ["evaluation", "assessment", "评价"],
            "监控": ["monitoring", "supervision", "监管"],
        }

        # 技术岗同义词（原有逻辑保留，作为technology类别的基础）
        self.tech_synonyms: Dict[str, List[str]] = {
            # Python相关
            "python": ["Python", "python"],
            "异步": ["async", "协程", "asyncio"],
            "装饰器": ["@property", "decorator"],
            "多线程": ["threading", "多进程", "并发"],
            "多进程": ["multiprocessing", "进程"],
            # Web相关
            "http": ["HTTP", "https"],
            "rest": ["REST", "RESTful", "restful"],
            "api": ["API", "接口"],
            "前端": ["frontend", "前端开发"],
            "后端": ["backend", "后端开发"],
            # 数据库相关
            "数据库": ["DB", "database", "数据库"],
            "sql": ["SQL", "MySQL", "PostgreSQL"],
            "redis": ["Redis", "缓存"],
            "索引": ["index", "索引"],
            # 算法相关
            "算法": ["algorithm", "算法"],
            "排序": ["sort", "排序算法"],
            "搜索": ["search", "查找"],
            # 系统设计
            "微服务": ["microservice", "服务化"],
            "分布式": ["distributed", "分布式系统"],
            "高并发": ["并发", "高并发", "concurrency"],
            "负载均衡": ["load balance", "负载均衡", "LB"],
            "缓存": ["cache", "缓存"],
            "消息队列": ["mq", "消息队列", "queue"],
            # 网络
            "tcp": ["TCP", "网络协议"],
            "udp": ["UDP"],
            "三次握手": ["握手", "连接建立"],
            "四次挥手": ["挥手", "连接关闭"],
        }

        # 岗位特定同义词映射（从JSON文件加载）
        self.category_synonyms: Dict[str, Dict[str, List[str]]] = {
            "technology": {},
            "finance": {},
            "sales": {},
        }

        # 从技能词典文件加载同义词
        self._load_category_synonyms()

    def _load_category_synonyms(self) -> None:
        """从技能词典JSON文件加载岗位特定同义词"""
        base_path = Path(__file__).resolve().parents[2] / "knowledge_base"

        for category in ["technology", "finance", "sales"]:
            file_path = base_path / f"skills_{category}.json"
            if file_path.exists():
                try:
                    with open(file_path, "r", encoding="utf-8") as f:
                        data = json.load(f)
                        skills = data.get("skills", [])

                        for skill in skills:
                            name = skill.get("name", "")
                            synonyms = skill.get("synonyms", [])

                            if name:
                                # 技能名称作为主键，同义词列表作为值
                                # 合并原有同义词（避免重复）
                                existing = self.category_synonyms[category].get(
                                    name, []
                                )
                                combined = list(
                                    dict.fromkeys(existing + synonyms + [name])
                                )
                                self.category_synonyms[category][name] = combined

                                # 同时注册每个同义词指向主名称的映射（便于反向查找）
                                for syn in synonyms:
                                    if (
                                        syn != name
                                        and syn not in self.category_synonyms[category]
                                    ):
                                        self.category_synonyms[category][syn] = combined

                except (json.JSONDecodeError, IOError) as e:
                    # 文件加载失败时保持空字典，不影响现有功能
                    print(
                        f"Warning: Failed to load {category} synonyms from {file_path}: {e}"
                    )

    def expand(self, query: str, category: Optional[str] = None) -> List[str]:
        """
        扩展查询关键词

        Args:
            query: 原始查询
            category: 岗位类别（technology/finance/sales），可选。
                     如未指定，使用通用+技术岗同义词（向后兼容）

        Returns:
            扩展后的关键词列表
        """
        # 分词
        tokens = re.split(r"[\s,，]+", query)
        expanded = list(tokens)

        # 确定使用的同义词词典
        # 策略：通用同义词 + 岗位特定同义词
        synonym_maps = [self.common_synonyms]

        if category and category in self.category_synonyms:
            # 使用指定岗位的同义词
            synonym_maps.append(self.category_synonyms[category])
        elif category == "technology" or category is None:
            # 默认/技术岗：保留原有tech_synonyms用于向后兼容
            synonym_maps.append(self.tech_synonyms)
            if category == "technology":
                synonym_maps.append(self.category_synonyms.get("technology", {}))

        # 同义词扩展
        for token in tokens:
            token_lower = token.lower()

            # 遍历所有同义词映射
            for syn_map in synonym_maps:
                # 直接匹配主键
                if token_lower in syn_map:
                    expanded.extend(syn_map[token_lower])
                else:
                    # 检查是否有大小写变体匹配
                    for key, syns in syn_map.items():
                        if token_lower in [s.lower() for s in syns]:
                            expanded.extend(syns)
                            break

        # 去重并保持顺序
        return list(dict.fromkeys(expanded))


class BM25Service:
    """BM25服务封装类"""

    def __init__(
        self, data_path: Optional[str] = None, k1: float = 1.5, b: float = 0.75
    ):
        """
        初始化BM25服务

        Args:
            data_path: 面试题库数据路径
            k1: BM25 k1参数
            b: BM25 b参数
        """
        self.bm25 = BM25(k1=k1, b=b)
        self.expander = KeywordExpander()
        self.data_path = data_path
        self.questions: List[Dict] = []
        self._loaded = False

    def load_data(self, data_path: Optional[str] = None) -> int:
        """
        加载面试题数据

        Args:
            data_path: 数据文件路径

        Returns:
            加载的题目数量
        """
        if data_path:
            self.data_path = data_path

        if not self.data_path:
            raise ValueError("数据路径未指定")

        # 加载JSON数据
        path = Path(self.data_path)
        if not path.exists():
            path = (
                Path(__file__).resolve().parents[2]
                / "knowledge_base"
                / "questions_technology.json"
            )

        if not path.exists():
            # 回退到旧路径（向后兼容）
            path = Path(__file__).parent.parent / "data" / "interview_questions.json"

        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)

        self.questions = data.get("questions", [])

        # 构建BM25索引
        self.bm25.fit(self.questions)
        self._loaded = True

        return len(self.questions)

    def search(
        self, query: str, top_k: int = 10, expand_keywords: bool = True
    ) -> List[Dict]:
        """
        搜索面试题

        Args:
            query: 查询文本
            top_k: 返回结果数量
            expand_keywords: 是否启用关键词扩展

        Returns:
            匹配结果列表
        """
        if not self._loaded:
            self.load_data()

        # 关键词扩展
        if expand_keywords:
            expanded = self.expander.expand(query)
            expanded_query = " ".join(expanded)
        else:
            expanded_query = query

        # BM25搜索
        bm25_results = self.bm25.search(expanded_query, top_k=top_k * 2)

        # 获取完整题目信息
        results = []
        for result in bm25_results:
            doc_id = result["id"]
            score = result["score"]

            # 查找对应题目
            for q in self.questions:
                if q["id"] == doc_id:
                    results.append(
                        {
                            "id": q["id"],
                            "question": q["question"],
                            "answer": q["answer"][:200] + "..."
                            if len(q["answer"]) > 200
                            else q["answer"],
                            "category": q["category"],
                            "subcategory": q.get("subcategory"),
                            "difficulty": q.get("difficulty"),
                            "question_type": q.get("question_type"),
                            "follow_up_ids": q.get("follow_up_ids", []),
                            "tags": q["tags"],
                            "score": score,
                        }
                    )
                    break

        return results[:top_k]

    def search_by_category(
        self, category: str, query: Optional[str] = None, top_k: int = 10
    ) -> List[Dict]:
        """
        按分类搜索题目

        Args:
            category: 分类名称
            query: 可选的查询文本
            top_k: 返回数量

        Returns:
            匹配结果列表
        """
        if not self._loaded:
            self.load_data()

        # 筛选分类
        filtered = [q for q in self.questions if q["category"] == category]

        # 如果有查询，使用BM25排序
        if query:
            bm25_temp = BM25(k1=self.bm25.k1, b=self.bm25.b)
            bm25_temp.fit(filtered)
            results = bm25_temp.search(query, top_k=top_k)

            # 合并结果
            output = []
            for r in results:
                for q in filtered:
                    if q["id"] == r["id"]:
                        output.append(
                            {
                                "id": q["id"],
                                "question": q["question"],
                                "answer": q["answer"][:200] + "..."
                                if len(q["answer"]) > 200
                                else q["answer"],
                                "category": q["category"],
                                "subcategory": q.get("subcategory"),
                                "difficulty": q.get("difficulty"),
                                "question_type": q.get("question_type"),
                                "follow_up_ids": q.get("follow_up_ids", []),
                                "tags": q["tags"],
                                "score": r["score"],
                            }
                        )
                        break
            return output[:top_k]

        # 无查询则返回该分类所有题目
        return [
            {
                "id": q["id"],
                "question": q["question"],
                "answer": q["answer"][:200] + "..."
                if len(q["answer"]) > 200
                else q["answer"],
                "category": q["category"],
                "subcategory": q.get("subcategory"),
                "difficulty": q.get("difficulty"),
                "question_type": q.get("question_type"),
                "follow_up_ids": q.get("follow_up_ids", []),
                "tags": q["tags"],
                "score": 1.0,
            }
            for q in filtered[:top_k]
        ]

    def get_categories(self) -> List[str]:
        """
        获取所有分类

        Returns:
            分类列表
        """
        if not self._loaded:
            self.load_data()

        categories = set(q["category"] for q in self.questions)
        return sorted(list(categories))

    def get_question_by_id(self, qid: int) -> Optional[Dict]:
        """
        根据ID获取题目

        Args:
            qid: 题目ID

        Returns:
            题目信息或None
        """
        if not self._loaded:
            self.load_data()

        for q in self.questions:
            if q["id"] == qid:
                return q
        return None


# 全局服务实例
_service: Optional[BM25Service] = None


def get_bm25_service() -> BM25Service:
    """获取全局BM25服务实例"""
    global _service
    if _service is None:
        _service = BM25Service()
    return _service
