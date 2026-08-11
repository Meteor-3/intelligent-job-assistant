from datetime import datetime, timedelta, timezone
from typing import Optional


SHANGHAI_TZ = timezone(timedelta(hours=8), name="Asia/Shanghai")


def utc_now_naive() -> datetime:
    """Return a naive UTC datetime for existing SQLite-backed columns."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def shanghai_now() -> datetime:
    """Return the current wall-clock time in Asia/Shanghai."""
    return datetime.now(SHANGHAI_TZ)


def serialize_utc_datetime(value: Optional[datetime]) -> Optional[str]:
    """Serialize datetime values with an explicit UTC offset.

    Most existing rows store timestamps as naive UTC values. If those values are
    returned as bare ISO strings, browsers may interpret them as local time and
    shift displays by eight hours. Treat naive values as UTC at API boundaries.
    """
    if value is None:
        return None

    aware_value = value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    return aware_value.astimezone(timezone.utc).isoformat()
