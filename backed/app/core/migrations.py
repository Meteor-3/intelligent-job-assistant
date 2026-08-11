# Database Migration Utilities
# 数据库迁移工具 - 用于SQLite的轻量级迁移

from typing import List, Tuple, Optional
from sqlalchemy import Engine, text, inspect
from sqlalchemy.orm import Session
import logging

logger = logging.getLogger(__name__)


def column_exists(engine: Engine, table_name: str, column_name: str) -> bool:
    """Check if a column exists in a table."""
    inspector = inspect(engine)
    columns = inspector.get_columns(table_name)
    return any(col["name"] == column_name for col in columns)


def add_column_if_not_exists(
    engine: Engine,
    table_name: str,
    column_name: str,
    column_type: str,
    nullable: bool = True,
    default: Optional[str] = None,
) -> bool:
    """
    Add a column to a table if it doesn't exist.

    Returns True if column was added, False if it already exists.
    """
    if column_exists(engine, table_name, column_name):
        logger.debug(f"Column {column_name} already exists in {table_name}")
        return False

    # Build ALTER TABLE statement
    sql = f"ALTER TABLE {table_name} ADD COLUMN {column_name} {column_type}"

    if not nullable:
        sql += " NOT NULL"

    if default is not None:
        sql += f" DEFAULT {default}"

    try:
        with engine.connect() as conn:
            conn.execute(text(sql))
            conn.commit()
        logger.info(f"Added column {column_name} to {table_name}")
        return True
    except Exception as e:
        logger.error(f"Failed to add column {column_name} to {table_name}: {e}")
        raise


def migrate_users_category(engine: Engine) -> int:
    """
    Migrate existing users to category='technology'.

    Returns the number of users updated.
    """
    # First ensure the column exists
    if not column_exists(engine, "users", "category"):
        logger.warning("Cannot migrate users: category column does not exist")
        return 0

    with Session(engine) as session:
        result = session.execute(
            text("UPDATE users SET category = 'technology' WHERE category IS NULL")
        )
        session.commit()
        updated_count = getattr(result, "rowcount", 0) or 0
        if updated_count > 0:
            logger.info(
                f"Migrated {updated_count} existing users to category='technology'"
            )
        return updated_count


def migrate_paused_interviews(engine: Engine) -> int:
    """Migrate legacy paused interviews to in_progress."""
    with Session(engine) as session:
        result = session.execute(
            text(
                "UPDATE interviews SET status = 'in_progress' WHERE status = 'paused'"
            )
        )
        session.commit()
        updated_count = getattr(result, "rowcount", 0) or 0
        if updated_count > 0:
            logger.info(
                "Migrated %s paused interviews to in_progress", updated_count
            )
        return updated_count


def _resume_file_columns_are_nullable(engine: Engine) -> bool:
    """Return True when resume file metadata columns allow NULL values."""
    with engine.connect() as conn:
        columns = conn.execute(text("PRAGMA table_info(resumes)")).fetchall()

    file_columns = {
        "filename",
        "original_filename",
        "file_path",
        "file_size",
        "file_type",
    }
    notnull_by_name = {row[1]: row[3] for row in columns}
    return all(notnull_by_name.get(column_name) == 0 for column_name in file_columns)


def _rebuild_resumes_table_with_nullable_files(engine: Engine) -> list:
    """Rebuild resumes table because SQLite cannot ALTER COLUMN NULLability."""
    with engine.connect() as conn:
        conn.execute(text("PRAGMA foreign_keys = OFF"))
        conn.execute(
            text(
                """
                CREATE TABLE resumes_new (
                    id INTEGER NOT NULL,
                    filename VARCHAR(255),
                    original_filename VARCHAR(255),
                    file_path VARCHAR(512),
                    file_size INTEGER,
                    file_type VARCHAR(50),
                    title VARCHAR(255),
                    source VARCHAR(20) NOT NULL DEFAULT 'upload',
                    user_id INTEGER NOT NULL,
                    status VARCHAR(20) NOT NULL,
                    progress INTEGER NOT NULL,
                    progress_message VARCHAR(255),
                    raw_content TEXT,
                    parsed_data JSON,
                    corrected_data JSON,
                    error_message TEXT,
                    created_at DATETIME NOT NULL,
                    updated_at DATETIME NOT NULL,
                    parsed_at DATETIME,
                    PRIMARY KEY (id)
                )
                """
            )
        )
        conn.execute(
            text(
                """
                INSERT INTO resumes_new (
                    id,
                    filename,
                    original_filename,
                    file_path,
                    file_size,
                    file_type,
                    title,
                    source,
                    user_id,
                    status,
                    progress,
                    progress_message,
                    raw_content,
                    parsed_data,
                    corrected_data,
                    error_message,
                    created_at,
                    updated_at,
                    parsed_at
                )
                SELECT
                    id,
                    filename,
                    original_filename,
                    file_path,
                    file_size,
                    file_type,
                    title,
                    COALESCE(source, 'upload'),
                    user_id,
                    status,
                    progress,
                    progress_message,
                    raw_content,
                    parsed_data,
                    corrected_data,
                    error_message,
                    created_at,
                    updated_at,
                    parsed_at
                FROM resumes
                """
            )
        )
        conn.execute(text("DROP TABLE resumes"))
        conn.execute(text("ALTER TABLE resumes_new RENAME TO resumes"))
        conn.execute(text("CREATE INDEX IF NOT EXISTS ix_resumes_id ON resumes (id)"))
        conn.execute(
            text("CREATE INDEX IF NOT EXISTS ix_resumes_user_id ON resumes (user_id)")
        )
        conn.commit()
        conn.execute(text("PRAGMA foreign_keys = ON"))
        foreign_key_issues = conn.execute(text("PRAGMA foreign_key_check")).fetchall()
        conn.commit()
        return [tuple(row) for row in foreign_key_issues]


def run_resume_migrations(engine: Engine) -> dict:
    """
    Run resume-related migrations.

    This function adds manual-resume columns, migrates parsed status values to
    ready, and rebuilds the SQLite table when legacy file columns are NOT NULL.
    """
    results = {
        "resumes_title_added": False,
        "resumes_source_added": False,
        "resumes_parsed_status_migrated": 0,
        "resumes_file_columns_nullable": False,
        "resumes_table_rebuilt": False,
        "resumes_foreign_key_check": [],
    }

    results["resumes_title_added"] = add_column_if_not_exists(
        engine, "resumes", "title", "VARCHAR(255)", nullable=True
    )
    results["resumes_source_added"] = add_column_if_not_exists(
        engine,
        "resumes",
        "source",
        "VARCHAR(20)",
        nullable=False,
        default="'upload'",
    )

    with Session(engine) as session:
        result = session.execute(
            text("UPDATE resumes SET status = 'ready' WHERE status = 'parsed'")
        )
        session.commit()
        results["resumes_parsed_status_migrated"] = getattr(result, "rowcount", 0) or 0

    if _resume_file_columns_are_nullable(engine):
        results["resumes_file_columns_nullable"] = True
        return results

    results["resumes_foreign_key_check"] = _rebuild_resumes_table_with_nullable_files(
        engine
    )
    results["resumes_table_rebuilt"] = True
    results["resumes_file_columns_nullable"] = _resume_file_columns_are_nullable(engine)

    return results


def run_category_migrations(engine: Engine) -> dict:
    """
    Run all category-related migrations.

    This function:
    1. Adds category column to users table if not exists
    2. Adds category column to job_descriptions table if not exists
    3. Adds job_category column to interviews table if not exists
    4. Migrates existing users to 'technology'

    Returns a dictionary with migration results.
    """
    results = {
        "users_category_added": False,
        "job_descriptions_category_added": False,
        "interviews_job_category_added": False,
        "interviews_job_id_added": False,
        "interviews_match_id_added": False,
        "interview_messages_evaluation_source_added": False,
        "interview_messages_evaluation_breakdown_added": False,
        "interview_messages_evaluation_confidence_added": False,
        "interview_messages_parent_question_id_added": False,
        "interview_messages_question_category_added": False,
        "interview_messages_question_source_added": False,
        "users_password_changed_at_added": False,
        "users_migrated": 0,
        "paused_interviews_migrated": 0,
    }

    # Add category column to users table
    results["users_category_added"] = add_column_if_not_exists(
        engine, "users", "category", "VARCHAR(50)", nullable=True
    )

    results["users_password_changed_at_added"] = add_column_if_not_exists(
        engine, "users", "password_changed_at", "DATETIME", nullable=True
    )

    # Add category column to job_descriptions table
    results["job_descriptions_category_added"] = add_column_if_not_exists(
        engine, "job_descriptions", "category", "VARCHAR(50)", nullable=True
    )

    # Add job_category column to interviews table
    results["interviews_job_category_added"] = add_column_if_not_exists(
        engine, "interviews", "job_category", "VARCHAR(50)", nullable=True
    )

    results["interviews_job_id_added"] = add_column_if_not_exists(
        engine, "interviews", "job_id", "INTEGER", nullable=True
    )

    results["interviews_match_id_added"] = add_column_if_not_exists(
        engine, "interviews", "match_id", "INTEGER", nullable=True
    )

    results["interview_messages_evaluation_source_added"] = add_column_if_not_exists(
        engine,
        "interview_messages",
        "evaluation_source",
        "VARCHAR(30)",
        nullable=True,
    )

    results["interview_messages_evaluation_breakdown_added"] = add_column_if_not_exists(
        engine,
        "interview_messages",
        "evaluation_breakdown",
        "TEXT",
        nullable=True,
    )

    results[
        "interview_messages_evaluation_confidence_added"
    ] = add_column_if_not_exists(
        engine,
        "interview_messages",
        "evaluation_confidence",
        "VARCHAR(20)",
        nullable=True,
    )

    results["interview_messages_parent_question_id_added"] = add_column_if_not_exists(
        engine,
        "interview_messages",
        "parent_question_id",
        "INTEGER",
        nullable=True,
    )

    results["interview_messages_question_category_added"] = add_column_if_not_exists(
        engine,
        "interview_messages",
        "question_category",
        "VARCHAR(100)",
        nullable=True,
    )

    results["interview_messages_question_source_added"] = add_column_if_not_exists(
        engine,
        "interview_messages",
        "question_source",
        "VARCHAR(30)",
        nullable=True,
    )

    # Migrate existing users to 'technology'
    results["users_migrated"] = migrate_users_category(engine)
    results["paused_interviews_migrated"] = migrate_paused_interviews(engine)

    return results
