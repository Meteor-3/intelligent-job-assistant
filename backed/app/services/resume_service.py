# Resume Service Layer
# 简历服务层 - 业务逻辑处理

import json
import os
import re
import shutil
import uuid
from functools import lru_cache
from html import escape
from io import BytesIO
from pathlib import Path
from typing import Optional, List, Dict, Any

from sqlalchemy.orm import Session
from fastapi import UploadFile, BackgroundTasks
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.models.resume import Resume
from app.models.user import User
from app.schemas.resume import ResumeCreate, ResumeUpdate, ParsedResumeData, ResumeStatus
from app.core.database import SessionLocal
from app.core.config import get_settings
from app.core.datetime_utils import shanghai_now, utc_now_naive
from app.core.logger import setup_logger
from app.services.ai_client import AIClient
from app.services.resume_parse_service import MinerUClient, LLMStructuredParser, ResumeParsePipeline

logger = setup_logger(__name__)

# Constants
UPLOAD_DIR = Path("uploads/resumes")
ALLOWED_EXTENSIONS = {".pdf", ".doc", ".docx", ".txt", ".png", ".jpg", ".jpeg"}
MAX_FILE_SIZE = 10 * 1024 * 1024  # 10MB
KNOWLEDGE_BASE_DIR = Path(__file__).resolve().parents[2] / "knowledge_base"
DEFAULT_SKILL_CATEGORY = "technology"
SUPPORTED_SKILL_CATEGORIES = {"technology", "finance", "sales"}
OPTIONAL_COMMON_SKILLS_FILE = KNOWLEDGE_BASE_DIR / "skills_common.json"


class ResumeService:
    """Service class for resume operations."""

    def __init__(self):
        self.upload_dir = UPLOAD_DIR
        self._ensure_upload_dir()

    def _ensure_upload_dir(self):
        """Ensure upload directory exists."""
        self.upload_dir.mkdir(parents=True, exist_ok=True)

    def _validate_file(self, file: UploadFile) -> tuple[bool, str]:
        """Validate uploaded file."""
        # Check extension
        ext = Path(file.filename or "").suffix.lower()
        if ext not in ALLOWED_EXTENSIONS:
            return (
                False,
                f"不支持的文件格式: {ext}. 支持的格式: {', '.join(ALLOWED_EXTENSIONS)}",
            )

        return True, ""

    def _generate_filename(self, original_filename: str) -> str:
        """Generate unique filename."""
        ext = Path(original_filename).suffix.lower()
        unique_id = uuid.uuid4().hex[:8]
        timestamp = shanghai_now().strftime("%Y%m%d_%H%M%S")
        return f"resume_{timestamp}_{unique_id}{ext}"

    async def create_resume(
        self, db: Session, file: UploadFile, user_id: Any
    ) -> Resume:
        """Create a new resume from uploaded file."""
        # Validate file
        is_valid, error_msg = self._validate_file(file)
        if not is_valid:
            raise ValueError(error_msg)

        # Check file size
        content = await file.read()
        if len(content) > MAX_FILE_SIZE:
            raise ValueError(f"文件大小超过限制 ({MAX_FILE_SIZE / 1024 / 1024}MB)")

        # Generate filename
        original_filename = file.filename or "unknown"
        filename = self._generate_filename(original_filename)
        file_path = self.upload_dir / filename

        # Save file
        with open(file_path, "wb") as f:
            f.write(content)

        # Determine file type
        ext = Path(original_filename).suffix.lower()
        file_type = ext.lstrip(".")

        # Create database record
        resume_data = ResumeCreate(
            filename=filename,
            original_filename=original_filename,
            file_path=str(file_path),
            file_size=len(content),
            file_type=file_type,
            user_id=int(user_id),
        )

        db_resume = Resume(**resume_data.model_dump())
        db.add(db_resume)
        db.commit()
        db.refresh(db_resume)

        logger.info(f"Created resume: id={db_resume.id}, filename={filename}")
        return db_resume

    def get_resume(self, db: Session, resume_id: int) -> Optional[Resume]:
        """Get resume by ID."""
        return db.query(Resume).filter(Resume.id == resume_id).first()

    def get_resumes_by_user(
        self, db: Session, user_id: int, skip: int = 0, limit: int = 100
    ) -> tuple[List[Resume], int]:
        """Get resumes by user ID with pagination."""
        query = db.query(Resume).filter(Resume.user_id == user_id)
        total = query.count()
        resumes = (
            query.order_by(Resume.created_at.desc()).offset(skip).limit(limit).all()
        )
        return resumes, total

    def update_resume(
        self, db: Session, resume_id: int, resume_update: ResumeUpdate
    ) -> Optional[Resume]:
        """Update resume information."""
        db_resume = self.get_resume(db, resume_id)
        if not db_resume:
            return None

        # Update fields
        update_data = resume_update.model_dump(exclude_unset=True)
        for field, value in update_data.items():
            setattr(db_resume, field, value)

        db_resume.updated_at = utc_now_naive()
        db.commit()
        db.refresh(db_resume)

        logger.info(f"Updated resume: id={resume_id}")
        return db_resume

    def delete_resume(self, db: Session, resume_id: int) -> bool:
        """Delete resume and associated file."""
        db_resume = self.get_resume(db, resume_id)
        if not db_resume:
            return False

        # Delete file
        try:
            if db_resume.file_path:
                file_path = Path(db_resume.file_path)
                if file_path.exists():
                    file_path.unlink()
                    logger.info(f"Deleted file: {file_path}")
        except Exception as e:
            logger.error(f"Failed to delete file: {e}")

        # Delete database record
        db.delete(db_resume)
        db.commit()

        logger.info(f"Deleted resume: id={resume_id}")
        return True

    def get_resume_content(self, db: Session, resume_id: int) -> Optional[str]:
        """Get raw content of resume."""
        db_resume = self.get_resume(db, resume_id)
        if not db_resume:
            return None

        return db_resume.raw_content

    def update_parsed_data(
        self,
        db: Session,
        resume_id: int,
        parsed_data: Dict[str, Any],
        raw_content: Optional[str] = None,
    ) -> Optional[Resume]:
        """Update parsed data for resume."""
        db_resume = self.get_resume(db, resume_id)
        if not db_resume:
            return None

        db_resume.parsed_data = parsed_data
        if raw_content:
            db_resume.raw_content = raw_content
            db_resume.parsed_at = utc_now_naive()
            db_resume.updated_at = utc_now_naive()

        db.commit()
        db.refresh(db_resume)

        logger.info(f"Updated parsed data for resume: id={resume_id}")
        return db_resume

    def update_corrected_data(
        self, db: Session, resume_id: int, corrected_data: Dict[str, Any], title: Optional[str] = None
    ) -> Optional[Resume]:
        """Update corrected data for resume."""
        db_resume = self.get_resume(db, resume_id)
        if not db_resume:
            return None

        db_resume.corrected_data = corrected_data
        if title is not None:
            db_resume.title = title
        # Auto-upgrade status from draft to ready
        if db_resume.status == ResumeStatus.DRAFT:
            db_resume.status = ResumeStatus.READY
            db_resume.updated_at = utc_now_naive()

        db.commit()
        db.refresh(db_resume)

        logger.info(f"Updated corrected data for resume: id={resume_id}")
        return db_resume

    def create_manual_resume(
        self, db: Session, user_id: int, title: Optional[str] = None
    ) -> Resume:
        """Create a blank manual resume."""
        resume_data = {
            "filename": None,
            "original_filename": None,
            "file_path": None,
            "file_size": None,
            "file_type": None,
            "user_id": int(user_id),
            "title": title or "我的简历",
            "source": "manual",
            "status": ResumeStatus.DRAFT,
            "parsed_data": {},
            "corrected_data": {},
        }

        db_resume = Resume(**resume_data)
        db.add(db_resume)
        db.commit()
        db.refresh(db_resume)

        logger.info(f"Created manual resume: id={db_resume.id}, title={resume_data['title']}")
        return db_resume

    def generate_resume_pdf(
        self, db: Session, resume_id: int, user_id: Optional[int] = None
    ) -> Optional[bytes]:
        """Generate a PDF export from corrected_data or parsed_data."""
        query = db.query(Resume).filter(Resume.id == resume_id)
        if user_id is not None:
            query = query.filter(Resume.user_id == user_id)

        resume = query.first()
        if not resume:
            return None

        data = _effective_resume_data(resume)
        buffer = BytesIO()
        doc = SimpleDocTemplate(
            buffer,
            pagesize=A4,
            rightMargin=20 * mm,
            leftMargin=20 * mm,
            topMargin=20 * mm,
            bottomMargin=20 * mm,
        )

        styles = getSampleStyleSheet()
        chinese_font = _register_pdf_font()
        title_style = ParagraphStyle(
            "ResumeTitle",
            parent=styles["Heading1"],
            fontName=chinese_font,
            fontSize=22,
            spaceAfter=18,
            alignment=1,
        )
        heading_style = ParagraphStyle(
            "ResumeHeading",
            parent=styles["Heading2"],
            fontName=chinese_font,
            fontSize=13,
            spaceBefore=10,
            spaceAfter=8,
        )
        normal_style = ParagraphStyle(
            "ResumeNormal",
            parent=styles["BodyText"],
            fontName=chinese_font,
            fontSize=10,
            leading=15,
            spaceAfter=5,
        )

        story: List[Any] = []
        title = resume.title or resume.original_filename or "我的简历"
        story.append(Paragraph(_safe_text(title), title_style))

        self._append_basic_info(story, data, heading_style, normal_style, chinese_font)
        self._append_list_section(story, "二、技能", _list_value(data, "skills"), heading_style, normal_style)
        self._append_record_section(
            story,
            "三、工作经历",
            _list_value(data, "workExperience", "work_experience"),
            ["company", "position", "startDate", "start_date", "endDate", "end_date", "description"],
            heading_style,
            normal_style,
        )
        self._append_record_section(
            story,
            "四、教育经历",
            _list_value(data, "education"),
            ["school", "institution", "degree", "major", "startDate", "start_date", "endDate", "end_date"],
            heading_style,
            normal_style,
        )
        self._append_record_section(
            story,
            "五、项目经历",
            _list_value(data, "projects"),
            ["name", "projectName", "role", "technologies", "description", "startDate", "start_date", "endDate", "end_date"],
            heading_style,
            normal_style,
        )
        self._append_list_section(
            story,
            "六、证书 / 语言 / 链接",
            _additional_items(data),
            heading_style,
            normal_style,
        )

        doc.build(story)
        pdf_bytes = buffer.getvalue()
        buffer.close()
        return pdf_bytes

    def _append_basic_info(
        self,
        story: List[Any],
        data: Dict[str, Any],
        heading_style: ParagraphStyle,
        normal_style: ParagraphStyle,
        chinese_font: str,
    ) -> None:
        story.append(Paragraph("一、基本信息", heading_style))
        rows = [
            ["姓名", _value(data, "name")],
            ["邮箱", _value(data, "email")],
            ["电话", _value(data, "phone")],
            ["所在地", _value(data, "location")],
            ["摘要", _value(data, "summary")],
        ]
        table_rows = [
            [Paragraph(_safe_text(label), normal_style), Paragraph(_safe_text(value or "-"), normal_style)]
            for label, value in rows
        ]
        table = Table(table_rows, colWidths=[32 * mm, 128 * mm])
        table.setStyle(_table_style(chinese_font))
        story.append(table)
        story.append(Spacer(1, 8))

    def _append_list_section(
        self,
        story: List[Any],
        title: str,
        items: List[Any],
        heading_style: ParagraphStyle,
        normal_style: ParagraphStyle,
    ) -> None:
        story.append(Paragraph(title, heading_style))
        if not items:
            story.append(Paragraph("-", normal_style))
            return
        for item in items:
            story.append(Paragraph(f"• {_safe_text(_format_value(item))}", normal_style))

    def _append_record_section(
        self,
        story: List[Any],
        title: str,
        records: List[Any],
        field_order: List[str],
        heading_style: ParagraphStyle,
        normal_style: ParagraphStyle,
    ) -> None:
        story.append(Paragraph(title, heading_style))
        if not records:
            story.append(Paragraph("-", normal_style))
            return
        for index, record in enumerate(records, 1):
            story.append(Paragraph(f"{index}. {_safe_text(_record_summary(record, field_order))}", normal_style))


def _register_pdf_font() -> str:
    try:
        pdfmetrics.registerFont(TTFont("SimSun", "simsun.ttc"))
        return "SimSun"
    except Exception:
        try:
            pdfmetrics.registerFont(TTFont("SimHei", "simhei.ttf"))
            return "SimHei"
        except Exception:
            return "Helvetica"


def _effective_resume_data(resume: Resume) -> Dict[str, Any]:
    corrected = resume.corrected_data if isinstance(resume.corrected_data, dict) else None
    parsed = resume.parsed_data if isinstance(resume.parsed_data, dict) else None
    return corrected or parsed or {}


def _value(data: Dict[str, Any], *keys: str) -> Any:
    for key in keys:
        value = data.get(key)
        if value not in (None, "", [], {}):
            return value
    return None


def _list_value(data: Dict[str, Any], *keys: str) -> List[Any]:
    value = _value(data, *keys)
    if value is None:
        return []
    if isinstance(value, list):
        return value
    return [value]


def _additional_items(data: Dict[str, Any]) -> List[str]:
    items: List[str] = []
    for label, key in [("证书", "certifications"), ("语言", "languages")]:
        values = _list_value(data, key)
        if values:
            items.append(f"{label}: {', '.join(_format_value(item) for item in values)}")

    links = _value(data, "links")
    if isinstance(links, dict):
        for name, url in links.items():
            if url:
                items.append(f"{name}: {_format_value(url)}")
    elif links:
        items.append(f"链接: {_format_value(links)}")
    return items


def _record_summary(record: Any, field_order: List[str]) -> str:
    if not isinstance(record, dict):
        return _format_value(record)

    parts: List[str] = []
    used = set()
    for key in field_order:
        value = record.get(key)
        if value in (None, "", [], {}):
            continue
        used.add(key)
        parts.append(_format_value(value))

    for key, value in record.items():
        if key not in used and value not in (None, "", [], {}):
            parts.append(_format_value(value))

    return " | ".join(parts) if parts else "-"


def _format_value(value: Any) -> str:
    if isinstance(value, dict):
        return ", ".join(f"{key}: {_format_value(item)}" for key, item in value.items() if item not in (None, "", [], {}))
    if isinstance(value, list):
        return ", ".join(_format_value(item) for item in value)
    return str(value)


def _safe_text(value: Any) -> str:
    return escape(_format_value(value)).replace("\n", "<br/>")


def _table_style(chinese_font: str) -> TableStyle:
    return TableStyle(
        [
            ("BACKGROUND", (0, 0), (0, -1), colors.lightgrey),
            ("TEXTCOLOR", (0, 0), (-1, -1), colors.black),
            ("ALIGN", (0, 0), (0, -1), "CENTER"),
            ("ALIGN", (1, 0), (1, -1), "LEFT"),
            ("FONTNAME", (0, 0), (-1, -1), chinese_font),
            ("FONTSIZE", (0, 0), (-1, -1), 10),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ]
    )


# Singleton instance
resume_service = ResumeService()


# ============== Background Task Functions ==============
# 注意：后台任务必须使用独立的 SessionLocal()，不能使用主线程传递的 Session


def process_resume_background(resume_id: int, file_path: str, file_type: str):
    """
    Background task to process resume with MinerU API + DeepSeek LLM.

    重要：此函数在后台线程中运行，必须使用独立的 SessionLocal()。
    不能使用主线程传递的 Session，否则会导致 Session 失效。
    """
    # Create independent database session for background task
    db = SessionLocal()

    try:
        logger.info(f"Starting background processing for resume {resume_id}")

        # Update status to processing
        resume = db.query(Resume).filter(Resume.id == resume_id).first()
        if not resume:
            logger.error(f"Resume not found: {resume_id}")
            return

        user = db.query(User).filter(User.id == resume.user_id).first()
        user_category = getattr(user, "category", None) if user else None

        resume.status = ResumeStatus.PROCESSING
        resume.progress = 0
        resume.progress_message = "正在初始化..."
        db.commit()

        # Initialize pipeline
        settings = get_settings()
        mineru_client = MinerUClient(
            token=settings.MINERU_TOKEN,
            base_url=settings.MINERU_API_BASE_URL,
            model_version=settings.MINERU_MODEL_VERSION,
            max_poll_iterations=settings.MINERU_MAX_POLL_ITERATIONS,
            poll_interval=settings.MINERU_POLL_INTERVAL_SECONDS,
            timeout=60.0,
        )
        llm_parser = LLMStructuredParser(ai_client=AIClient(settings))
        pipeline = ResumeParsePipeline(
            mineru_client=mineru_client,
            llm_parser=llm_parser,
        )

        # Type narrowing: resume is guaranteed non-None here (returned early if None)
        _resume: Resume = resume  # type: ignore[assignment]

        def progress_callback(progress: int, message: str) -> None:
            """Update resume progress in database (swallows db errors)."""
            try:
                _resume.progress = progress
                _resume.progress_message = message
                db.commit()
            except Exception as exc:
                logger.warning(
                    "Progress callback db error | progress=%s | exc_type=%s",
                    progress,
                    type(exc).__name__,
                )

        # Execute pipeline
        parsed_data, raw_content = pipeline.parse(
            file_path=file_path,
            filename=os.path.basename(file_path),
            file_type=file_type,
            category=user_category,
            progress_callback=progress_callback,
        )

        # Store results (progress already updated by pipeline via callback)
        resume.raw_content = raw_content
        resume.parsed_data = parsed_data
        resume.status = ResumeStatus.READY
        resume.parsed_at = utc_now_naive()
        resume.error_message = None
        db.commit()

        logger.info(f"Completed background processing for resume {resume_id}")

    except Exception as e:
        logger.error(f"Background processing error: {e}")
        try:
            resume = db.query(Resume).filter(Resume.id == resume_id).first()
            if resume:
                _set_error_status(db, resume, f"处理失败: {str(e)}")
        except Exception as inner_e:
            logger.error(f"Failed to set error status: {inner_e}")
    finally:
        db.close()


def _set_error_status(db: Session, resume: Resume, error_msg: str):
    resume.status = ResumeStatus.ERROR
    resume.error_message = error_msg
    resume.progress = 0
    db.commit()


def _extract_text_from_file(file_path: str, file_type: str) -> str:
    """Extract text from file using appropriate method."""
    file_type = file_type.lower()

    if file_type in ["pdf"]:
        return _extract_from_pdf(file_path)
    elif file_type in ["doc", "docx"]:
        return _extract_from_docx(file_path)
    elif file_type in ["txt"]:
        return _extract_from_txt(file_path)
    elif file_type in ["png", "jpg", "jpeg"]:
        return _extract_from_image(file_path)
    else:
        raise ValueError(f"不支持的文件类型: {file_type}")


def _extract_from_pdf(file_path: str) -> str:
    """Extract text from PDF file."""
    try:
        import pdfplumber

        text = ""
        with pdfplumber.open(file_path) as pdf:
            for page in pdf.pages:
                text += page.extract_text() or ""
                text += "\n"
        return text.strip()
    except ImportError:
        logger.warning("pdfplumber not installed, trying PyPDF2")
        try:
            import PyPDF2

            text = ""
            with open(file_path, "rb") as file:
                pdf_reader = PyPDF2.PdfReader(file)
                for page in pdf_reader.pages:
                    text += page.extract_text() or ""
                    text += "\n"
            return text.strip()
        except ImportError:
            raise ImportError(
                "请安装 pdfplumber 或 PyPDF2: pip install pdfplumber PyPDF2"
            )
    except Exception as e:
        logger.error(f"PDF extraction error: {e}")
        raise


def _extract_from_docx(file_path: str) -> str:
    """Extract text from DOCX file."""
    try:
        from docx import Document

        doc = Document(file_path)
        text = "\n".join([paragraph.text for paragraph in doc.paragraphs])
        return text.strip()
    except ImportError:
        raise ImportError("请安装 python-docx: pip install python-docx")
    except Exception as e:
        logger.error(f"DOCX extraction error: {e}")
        raise


def _extract_from_txt(file_path: str) -> str:
    """Extract text from TXT file."""
    try:
        with open(file_path, "r", encoding="utf-8") as file:
            return file.read()
    except UnicodeDecodeError:
        # Try different encoding
        with open(file_path, "r", encoding="gbk") as file:
            return file.read()


def _extract_from_image(file_path: str) -> str:
    """Extract text from image using OCR."""
    try:
        import importlib

        paddleocr_module = importlib.import_module("paddleocr")
        PaddleOCR = getattr(paddleocr_module, "PaddleOCR")

        # Initialize PaddleOCR (will download models on first run)
        ocr = PaddleOCR(use_angle_cls=True, lang="ch", show_log=False)

        # Perform OCR
        result = ocr.ocr(file_path, cls=True)

        # Extract text from result
        texts = []
        if result and result[0]:
            for line in result[0]:
                if line:
                    texts.append(line[1][0])  # Extract text content

        return "\n".join(texts)
    except ImportError:
        logger.warning("PaddleOCR not installed, using fallback")
        raise ImportError("请安装 PaddleOCR: pip install paddlepaddle paddleocr")
    except Exception as e:
        logger.error(f"OCR extraction error: {e}")
        raise


def _normalize_skill_category(category: Optional[str]) -> str:
    normalized = (category or "").strip().lower()
    if normalized in SUPPORTED_SKILL_CATEGORIES:
        return normalized
    if normalized:
        logger.warning(
            "Unknown resume skill category '%s', falling back to %s",
            category,
            DEFAULT_SKILL_CATEGORY,
        )
    return DEFAULT_SKILL_CATEGORY


def _contains_cjk(value: str) -> bool:
    return any("\u4e00" <= char <= "\u9fff" for char in value)


def _skill_term_matches(raw_text: str, text_lower: str, term: str) -> bool:
    normalized_term = term.strip().casefold()
    if not normalized_term:
        return False

    if _contains_cjk(term):
        return normalized_term in text_lower

    pattern = rf"(?<![A-Za-z0-9]){re.escape(normalized_term)}(?![A-Za-z0-9])"
    return re.search(pattern, text_lower) is not None


def _load_skill_file(file_path: Path) -> List[Dict[str, Any]]:
    with file_path.open("r", encoding="utf-8") as file:
        payload = json.load(file)

    skills = payload.get("skills", [])
    if not isinstance(skills, list):
        raise ValueError(f"Invalid skill dictionary format: {file_path}")

    return [skill for skill in skills if isinstance(skill, dict)]


@lru_cache(maxsize=None)
def _load_skill_entries(category: str) -> List[Dict[str, Any]]:
    normalized_category = _normalize_skill_category(category)
    file_paths: List[Path] = []

    if OPTIONAL_COMMON_SKILLS_FILE.exists():
        file_paths.append(OPTIONAL_COMMON_SKILLS_FILE)

    category_file = KNOWLEDGE_BASE_DIR / f"skills_{normalized_category}.json"
    if not category_file.exists() and normalized_category != DEFAULT_SKILL_CATEGORY:
        logger.warning(
            "Skill dictionary %s missing, falling back to %s",
            category_file.name,
            DEFAULT_SKILL_CATEGORY,
        )
        category_file = KNOWLEDGE_BASE_DIR / f"skills_{DEFAULT_SKILL_CATEGORY}.json"

    if not category_file.exists():
        raise FileNotFoundError(f"Skill dictionary not found: {category_file}")

    file_paths.append(category_file)

    skill_entries: List[Dict[str, Any]] = []
    for file_path in file_paths:
        skill_entries.extend(_load_skill_file(file_path))

    return skill_entries


def _extract_skills_from_text(
    raw_text: str, category: Optional[str] = None
) -> List[str]:
    text_lower = raw_text.casefold()
    skills: List[str] = []
    seen = set()

    for entry in _load_skill_entries(_normalize_skill_category(category)):
        canonical_name = str(entry.get("name", "")).strip()
        if not canonical_name:
            continue

        match_terms = [canonical_name]
        synonyms = entry.get("synonyms", [])
        if isinstance(synonyms, list):
            match_terms.extend(
                synonym.strip()
                for synonym in synonyms
                if isinstance(synonym, str) and synonym.strip()
            )

        if any(_skill_term_matches(raw_text, text_lower, term) for term in match_terms):
            canonical_key = canonical_name.casefold()
            if canonical_key not in seen:
                skills.append(canonical_name)
                seen.add(canonical_key)

    return skills


def _parse_resume_structure(
    raw_text: str, category: Optional[str] = None
) -> Dict[str, Any]:
    """
    Parse resume structure from raw text.
    This is a basic implementation - in production, use NLP/LLM for better extraction.
    """
    lines = raw_text.split("\n")
    lines = [line.strip() for line in lines if line.strip()]

    parsed = {
        "name": None,
        "email": None,
        "phone": None,
        "location": None,
        "summary": None,
        "skills": [],
        "work_experience": [],
        "education": [],
        "projects": [],
        "certifications": [],
        "languages": [],
        "links": {},
    }

    email_pattern = r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b"
    emails = re.findall(email_pattern, raw_text)
    if emails:
        parsed["email"] = emails[0]

    # Extract phone
    phone_pattern = r"(?:\+?86)?1[3-9]\d{9}|\d{3,4}-\d{7,8}"
    phones = re.findall(phone_pattern, raw_text)
    if phones:
        parsed["phone"] = phones[0]

    # Extract name (assume first line is name if it's short)
    if lines and len(lines[0]) < 20:
        parsed["name"] = lines[0]

    parsed["skills"] = _extract_skills_from_text(raw_text, category=category)

    # Store raw lines for reference
    parsed["raw_lines"] = lines[:50]  # First 50 lines

    return parsed
