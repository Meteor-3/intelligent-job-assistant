# Interview Questions Router
# 面试题库查询接口

from typing import List, Optional
from pydantic import BaseModel, Field, ConfigDict
from fastapi import APIRouter, Query, HTTPException, Depends

from app.services.bm25_service import get_bm25_service, BM25Service
from app.models.user import User
from app.routers.auth import get_current_user


# ============== Schemas ==============


class QuestionBase(BaseModel):
    """题目基础信息"""

    id: int
    question: str
    answer: str
    category: str
    tags: List[str]


class QuestionResponse(QuestionBase):
    """题目响应"""

    model_config = ConfigDict(from_attributes=True)

    score: Optional[float] = None

class SearchRequest(BaseModel):
    """搜索请求"""

    query: str = Field(..., description="查询文本", min_length=1)
    top_k: int = Field(10, description="返回结果数量", ge=1, le=100)
    category: Optional[str] = Field(None, description="按分类筛选")
    expand_keywords: bool = Field(True, description="是否启用关键词扩展")


class SearchResponse(BaseModel):
    """搜索响应"""

    total: int
    results: List[QuestionResponse]
    query: str
    expanded_query: Optional[str] = None


class CategoryResponse(BaseModel):
    """分类信息"""

    name: str
    count: int


# ============== Router ==============

router = APIRouter(
    prefix="/interview",
    tags=["面试题库"],
    responses={404: {"description": "资源未找到"}},
)


# ============== Endpoints ==============


def build_question_response(item: dict) -> QuestionResponse:
    return QuestionResponse(**item)


def build_search_response(results: list[dict], query: str, expanded_query: Optional[str]) -> SearchResponse:
    return SearchResponse(
        total=len(results),
        results=[build_question_response(result) for result in results],
        query=query,
        expanded_query=expanded_query,
    )


@router.get("/questions", response_model=SearchResponse)
async def search_questions(
    q: str = Query(..., description="查询文本"),
    top_k: int = Query(10, description="返回结果数量", ge=1, le=100),
    category: Optional[str] = Query(None, description="按分类筛选"),
    expand: bool = Query(True, description="是否启用关键词扩展"),
    current_user: User = Depends(get_current_user),
):
    """
    搜索面试题

    - **q**: 查询文本
    - **top_k**: 返回结果数量
    - **category**: 可选的分类筛选
    - **expand**: 是否启用关键词扩展
    """
    service = get_bm25_service()

    # 分类筛选
    if category:
        results = service.search_by_category(
            category=category, query=q if q else None, top_k=top_k
        )
        # 构建扩展查询
        expanded = None
        if expand and q:
            expander = service.expander
            expanded = " ".join(expander.expand(q))

        return build_search_response(results, q, expanded)

    # 全文搜索
    results = service.search(query=q, top_k=top_k, expand_keywords=expand)

    # 获取扩展后的查询
    expanded = None
    if expand:
        expander = service.expander
        expanded = " ".join(expander.expand(q))

    return build_search_response(results, q, expanded)


@router.get("/questions/{question_id}", response_model=QuestionResponse)
async def get_question(
    question_id: int,
    current_user: User = Depends(get_current_user),
):
    """
    根据ID获取题目详情

    - **question_id**: 题目ID
    """
    service = get_bm25_service()
    question = service.get_question_by_id(question_id)

    if not question:
        raise HTTPException(status_code=404, detail="题目不存在")

    return QuestionResponse(**question)


@router.get("/categories", response_model=List[CategoryResponse])
async def get_categories(current_user: User = Depends(get_current_user)):
    """
    获取所有题目分类及数量
    """
    service = get_bm25_service()
    questions = service.questions

    # 统计每个分类的题目数量
    category_count = {}
    for q in questions:
        cat = q.get("category", "未分类")
        category_count[cat] = category_count.get(cat, 0) + 1

    return [
        CategoryResponse(name=name, count=count)
        for name, count in sorted(category_count.items(), key=lambda x: -x[1])
    ]


@router.get("/categories/{category}/questions", response_model=SearchResponse)
async def get_questions_by_category(
    category: str,
    q: Optional[str] = Query(None, description="可选的查询文本"),
    top_k: int = Query(50, description="返回结果数量", ge=1, le=200),
    current_user: User = Depends(get_current_user),
):
    """
    获取指定分类的题目

    - **category**: 分类名称
    - **q**: 可选的查询文本
    - **top_k**: 返回结果数量
    """
    service = get_bm25_service()

    results = service.search_by_category(
        category=category, query=q if q else None, top_k=top_k
    )

    return build_search_response(results, q or f"分类:{category}", None)


@router.get("/tags", response_model=List[str])
async def get_all_tags(current_user: User = Depends(get_current_user)):
    """
    获取所有标签
    """
    service = get_bm25_service()
    questions = service.questions

    # 收集所有标签
    all_tags = set()
    for q in questions:
        tags = q.get("tags", [])
        all_tags.update(tags)

    return sorted(list(all_tags))


@router.get("/tags/{tag}/questions", response_model=SearchResponse)
async def get_questions_by_tag(
    tag: str,
    top_k: int = Query(50, description="返回结果数量", ge=1, le=200),
    current_user: User = Depends(get_current_user),
):
    """
    获取包含指定标签的题目

    - **tag**: 标签名称
    - **top_k**: 返回结果数量
    """
    service = get_bm25_service()
    questions = service.questions

    # 筛选包含该标签的题目
    filtered = [q for q in questions if tag in q.get("tags", [])]

    results = []
    for q in filtered[:top_k]:
        results.append(
            {
                "id": q["id"],
                "question": q["question"],
                "answer": q["answer"][:200] + "..."
                if len(q["answer"]) > 200
                else q["answer"],
                "category": q["category"],
                "tags": q["tags"],
                "score": 1.0,
            }
        )

    return build_search_response(results, f"标签:{tag}", None)


@router.post("/search", response_model=SearchResponse)
async def search_questions_post(request: SearchRequest):
    """
    POST方式搜索面试题（用于复杂查询场景）

    - **request**: 搜索请求参数
    """
    service = get_bm25_service()

    if request.category:
        results = service.search_by_category(
            category=request.category,
            query=request.query if request.query else None,
            top_k=request.top_k,
        )
    else:
        results = service.search(
            query=request.query,
            top_k=request.top_k,
            expand_keywords=request.expand_keywords,
        )

    return build_search_response(results, request.query, None)
