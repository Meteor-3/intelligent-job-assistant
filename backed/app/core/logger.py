# Logging System
# 日志系统 - 按天分割配置

import os
import time
import logging
from logging.handlers import TimedRotatingFileHandler
from uvicorn.logging import DefaultFormatter

from app.core.config import get_settings


class SafeTimedRotatingFileHandler(TimedRotatingFileHandler):
    def doRollover(self):
        try:
            super().doRollover()
        except PermissionError:
            if self.stream:
                try:
                    self.stream.close()
                except Exception:
                    pass
            self.stream = self._open()

            current_time = int(time.time())
            next_rollover = self.computeRollover(current_time)
            while next_rollover <= current_time:
                next_rollover += self.interval
            self.rolloverAt = next_rollover


def setup_logger(name: str) -> logging.Logger:
    """Setup logger with daily rotation."""
    settings = get_settings()

    logger = logging.getLogger(name)

    # Avoid duplicate handlers
    if logger.handlers:
        return logger

    logger.setLevel(getattr(logging, settings.LOG_LEVEL))

    # Console handler
    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.DEBUG)
    console_format = DefaultFormatter(
        fmt="%(levelprefix)s %(message)s",
        use_colors=True,
    )
    console_handler.setFormatter(console_format)
    logger.addHandler(console_handler)

    # File handler with daily rotation
    if settings.LOG_DAILY:
        log_dir = settings.LOG_DIR
        os.makedirs(log_dir, exist_ok=True)

        log_file = os.path.join(log_dir, f"{settings.APP_NAME}.log")
        file_handler = SafeTimedRotatingFileHandler(
            log_file,
            when="midnight",
            interval=1,
            backupCount=30,  # Keep 30 days of logs
            encoding="utf-8",
            delay=True,
        )
        file_handler.setLevel(logging.DEBUG)
        file_handler.suffix = "%Y-%m-%d"

        file_format = logging.Formatter(
            "%(asctime)s - %(name)s - %(levelname)s - %(filename)s:%(lineno)d - %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )
        file_handler.setFormatter(file_format)
        logger.addHandler(file_handler)

    return logger
