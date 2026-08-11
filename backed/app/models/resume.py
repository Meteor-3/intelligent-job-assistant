# Resume Database Model
# 简历数据库模型

from datetime import datetime
from typing import Optional, Dict, Any

from sqlalchemy import Column, Integer, String, DateTime, Text, JSON
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.core.datetime_utils import serialize_utc_datetime, utc_now_naive


class Resume(Base):
    """Resume model for storing resume information."""

    __tablename__ = "resumes"
    __table_args__ = {"extend_existing": True}

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)

    # Basic info
    filename: Mapped[Optional[str]] = mapped_column(
        String(255), nullable=True, default=None
    )
    original_filename: Mapped[Optional[str]] = mapped_column(
        String(255), nullable=True, default=None
    )
    file_path: Mapped[Optional[str]] = mapped_column(
        String(512), nullable=True, default=None
    )
    file_size: Mapped[Optional[int]] = mapped_column(
        Integer, nullable=True, default=None
    )
    file_type: Mapped[Optional[str]] = mapped_column(
        String(50), nullable=True, default=None
    )  # pdf, doc, docx, etc.
    title: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    source: Mapped[str] = mapped_column(String(20), default="upload", nullable=False)

    # User association
    user_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)

    # Status tracking
    status: Mapped[str] = mapped_column(
        String(20),
        default="uploaded",  # uploaded, processing, ready, error, draft
        nullable=False,
    )

    # Progress for real-time updates (0-100)
    progress: Mapped[int] = mapped_column(Integer, default=0)
    progress_message: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)

    # Raw content (OCR text)
    raw_content: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Parsed data (structured JSON)
    parsed_data: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON, nullable=True)

    # Corrected data (manual corrections)
    corrected_data: Mapped[Optional[Dict[str, Any]]] = mapped_column(
        JSON, nullable=True
    )

    # Error info
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Timestamps
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now_naive)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=utc_now_naive, onupdate=utc_now_naive
    )
    parsed_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)

    # 反向关系 - ResumeGenerationSession
    generation_session = relationship(
        "ResumeGenerationSession",
        back_populates="final_resume",
        uselist=False,
    )

    def __repr__(self) -> str:
        return f"<Resume(id={self.id}, filename={self.filename}, status={self.status})>"

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            "id": self.id,
            "filename": self.filename,
            "original_filename": self.original_filename,
            "file_path": self.file_path,
            "file_size": self.file_size,
            "file_type": self.file_type,
            "title": self.title,
            "source": self.source,
            "user_id": self.user_id,
            "status": self.status,
            "progress": self.progress,
            "progress_message": self.progress_message,
            "raw_content": self.raw_content,
            "parsed_data": self.parsed_data,
            "corrected_data": self.corrected_data,
            "error_message": self.error_message,
            "created_at": serialize_utc_datetime(self.created_at),
            "updated_at": serialize_utc_datetime(self.updated_at),
            "parsed_at": serialize_utc_datetime(self.parsed_at),
        }
