# Database Configuration
# 数据库配置模块
from typing import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base

from app.core.config import get_settings
from app.core.migrations import run_category_migrations, run_resume_migrations

settings = get_settings()

# Create sync engine (SQLite built-in, no additional install needed)
DATABASE_URL = settings.DATABASE_URL.replace("sqlite+aiosqlite", "sqlite")
engine = create_engine(
    DATABASE_URL,
    echo=False,
    future=True,
    connect_args={"check_same_thread": False},
)

# Create session factory
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# Create declarative base
Base = declarative_base()


def run_migrations() -> dict:
    results = run_category_migrations(engine)
    results.update(run_resume_migrations(engine))
    return results


def get_db() -> Generator:
    """Dependency for database session."""
    db = SessionLocal()
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
