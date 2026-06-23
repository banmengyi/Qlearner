from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from .config import settings


try:
    APP_TZ = ZoneInfo(settings.app_timezone)
except ZoneInfoNotFoundError:
    APP_TZ = ZoneInfo("Asia/Shanghai")


def utc_now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def local_now() -> datetime:
    return datetime.now(APP_TZ)


def local_today() -> date:
    return local_now().date()


def to_local(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(APP_TZ)


def local_date(value: datetime | None) -> date | None:
    local_value = to_local(value)
    return local_value.date() if local_value else None


def format_local_datetime(value: datetime | None, fmt: str = "%Y-%m-%d %H:%M:%S") -> str:
    local_value = to_local(value)
    return local_value.strftime(fmt) if local_value else ""


def local_day_bounds_utc(day: date) -> tuple[datetime, datetime]:
    start_local = datetime.combine(day, time.min, tzinfo=APP_TZ)
    end_local = start_local + timedelta(days=1)
    return (
        start_local.astimezone(timezone.utc).replace(tzinfo=None),
        end_local.astimezone(timezone.utc).replace(tzinfo=None),
    )


def local_range_bounds_utc(start_date: date, end_date: date) -> tuple[datetime, datetime]:
    start_local = datetime.combine(start_date, time.min, tzinfo=APP_TZ)
    end_local = datetime.combine(end_date, time.min, tzinfo=APP_TZ) + timedelta(days=1)
    return (
        start_local.astimezone(timezone.utc).replace(tzinfo=None),
        end_local.astimezone(timezone.utc).replace(tzinfo=None),
    )
