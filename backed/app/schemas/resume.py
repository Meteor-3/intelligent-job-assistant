# Resume Pydantic Schemas
# 简历 Pydantic 数据模型

from datetime import datetime
from typing import Optional, Dict, Any, List
from pydantic import BaseModel, Field, field_serializer

from app.core.datetime_utils import serialize_utc_datetime


class ResumeStatus:
    UPLOADED = "uploaded"
    PROCESSING = "processing"
    READY = "ready"
    ERROR = "error"
    DRAFT = "draft"
    FAILED = "failed"


# ============== Base Schemas ==============


class ResumeBase(BaseModel):
    """Base resume schema with common fields."""

    filename: str = Field(..., description="存储的文件名")
    original_filename: str = Field(..., description="原始文件名")


# ============== Request Schemas ==============


class ResumeCreate(BaseModel):
    """Schema for creating a new resume."""

    filename: str
    original_filename: str
    file_path: str
    file_size: int
    file_type: str
    user_id: int


class ResumeUpdate(BaseModel):
    """Schema for updating resume information."""

    filename: Optional[str] = None
    original_filename: Optional[str] = None
    title: Optional[str] = None
    status: Optional[str] = None
    progress: Optional[int] = None
    progress_message: Optional[str] = None


class ResumeCorrect(BaseModel):
    """Schema for manual correction of parsed data."""

    corrected_data: Dict[str, Any] = Field(..., description="校正后的结构化数据")
    title: Optional[str] = Field(None, description="简历标题")


class ResumeCreateManual(BaseModel):
    """Schema for manually creating a blank resume."""

    title: Optional[str] = None


# ============== Response Schemas ==============


class ResumeResponse(BaseModel):
    """Schema for resume response."""

    id: int
    filename: Optional[str] = None
    original_filename: Optional[str] = None
    file_path: Optional[str] = None
    file_size: Optional[int] = None
    file_type: Optional[str] = None
    title: Optional[str] = None
    source: str = "upload"
    user_id: int
    status: str
    progress: int
    progress_message: Optional[str] = None
    parsed_data: Optional[Dict[str, Any]] = None
    corrected_data: Optional[Dict[str, Any]] = None
    error_message: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    parsed_at: Optional[datetime] = None

    model_config = {"from_attributes": True}

    @field_serializer("created_at", "updated_at", "parsed_at")
    def serialize_datetimes(self, value: Optional[datetime]) -> Optional[str]:
        return serialize_utc_datetime(value)

    @classmethod
    def from_orm_with_extra(cls, obj) -> "ResumeResponse":
        """Create response from ORM object with extra processing."""
        # Handle parsed_data field mapping
        data = {
            "id": obj.id,
            "filename": obj.filename,
            "original_filename": obj.original_filename,
            "file_path": obj.file_path,
            "file_size": obj.file_size,
            "file_type": obj.file_type,
            "title": obj.title,
            "source": obj.source,
            "user_id": obj.user_id,
            "status": obj.status,
            "progress": obj.progress,
            "progress_message": obj.progress_message,
            "parsed_data": obj.parsed_data or {},
            "corrected_data": obj.corrected_data,
            "error_message": obj.error_message,
            "created_at": obj.created_at,
            "updated_at": obj.updated_at,
            "parsed_at": obj.parsed_at,
        }
        return cls(**data)


class ResumeListResponse(BaseModel):
    """Schema for resume list response."""

    items: List[ResumeResponse]
    total: int
    page: int
    page_size: int


class ResumeContentResponse(BaseModel):
    """Schema for resume raw content response."""

    id: int
    filename: Optional[str] = None
    original_filename: Optional[str] = None
    raw_content: Optional[str] = None
    file_type: Optional[str] = None


class ResumeParseResponse(BaseModel):
    """Schema for resume parse response."""

    id: int
    status: str
    progress: int
    progress_message: Optional[str] = None
    parsed_data: Optional[Dict[str, Any]] = None
    error_message: Optional[str] = None


class ResumeProgressResponse(BaseModel):
    """Schema for resume progress response (for SSE streaming)."""

    id: int
    status: str
    progress: int
    progress_message: Optional[str] = None
    parsed_data: Optional[Dict[str, Any]] = None
    error_message: Optional[str] = None


class ResumeDeleteResponse(BaseModel):
    """Schema for resume delete response."""

    id: int
    message: str


# ============== Internal Data Schemas ==============


class ParsedResumeData(BaseModel):
    """Schema for parsed resume structured data."""

    # Personal Info
    name: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    location: Optional[str] = None

    # Professional Info
    summary: Optional[str] = None
    skills: List[str] = Field(default_factory=list)

    # Experience
    work_experience: List[Dict[str, Any]] = Field(default_factory=list)

    # Education
    education: List[Dict[str, Any]] = Field(default_factory=list)

    # Projects
    projects: List[Dict[str, Any]] = Field(default_factory=list)

    # Certifications
    certifications: List[str] = Field(default_factory=list)

    # Languages
    languages: List[str] = Field(default_factory=list)

    # Additional
    links: Dict[str, str] = Field(default_factory=dict)  # LinkedIn, GitHub, etc.

    model_config = {
        "extra": "allow"  # Allow extra fields for flexibility
    }
