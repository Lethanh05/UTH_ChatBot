"""Resolve schedule lookup terms into explicit calendar date ranges."""

from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
import re
from typing import Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


ScheduleScope = Literal["day", "week"]

try:
    VIETNAM_TIME = ZoneInfo("Asia/Ho_Chi_Minh")
except ZoneInfoNotFoundError:
    # Windows may lack IANA data. Current Vietnam time is UTC+07 year-round.
    VIETNAM_TIME = timezone(timedelta(hours=7))


@dataclass(frozen=True)
class SchedulePeriod:
    scope: ScheduleScope
    start: date
    end: date

    def api_fields(self):
        return {"scope": self.scope, "startDate": self.start.isoformat(), "endDate": self.end.isoformat()}


def vietnam_today(now=None):
    return (now.astimezone(VIETNAM_TIME) if now is not None else datetime.now(VIETNAM_TIME)).date()


def parse_iso_date(value):
    parsed = date.fromisoformat(value)
    if parsed.isoformat() != value:
        raise ValueError("Expected YYYY-MM-DD")
    return parsed


def resolve_schedule_period(term: str, *, today: date) -> tuple[ScheduleScope, date, date]:
    """Return the scope and inclusive date range for a schedule lookup term."""
    if term in ("today", "tomorrow", "yesterday"):
        offset = {"today": 0, "tomorrow": 1, "yesterday": -1}[term]
        target = today + timedelta(days=offset)
        return "day", target, target

    if term in ("", "this_week", "next_week", "last_week"):
        week_offset = {"": 0, "this_week": 0, "next_week": 1, "last_week": -1}[term]
        monday = today - timedelta(days=today.weekday()) + timedelta(weeks=week_offset)
        return "week", monday, monday + timedelta(days=6)

    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", term):
        target = parse_iso_date(term)
        return "day", target, target

    if re.fullmatch(r"\d{1,2}/\d{1,2}/\d{4}", term):
        target = datetime.strptime(term, "%d/%m/%Y").date()
        return "day", target, target

    raise ValueError(f"Unsupported schedule period: {term!r}")


def period_for_date(target: date, scope: ScheduleScope):
    if scope == "day":
        return SchedulePeriod("day", target, target)
    return SchedulePeriod(*resolve_schedule_period("this_week", today=target))
