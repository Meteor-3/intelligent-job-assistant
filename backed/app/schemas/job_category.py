from typing import List, Literal

from pydantic import BaseModel


JobCategoryId = Literal["technology", "finance", "sales"]


class JobCategoryMetadata(BaseModel):
    id: JobCategoryId
    name: str
    description: str
    subcategories: List[str]


class JobCategoryListResponse(BaseModel):
    categories: List[JobCategoryMetadata]
