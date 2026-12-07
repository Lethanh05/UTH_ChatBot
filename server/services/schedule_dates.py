"""Resolve schedule lookup terms into explicit calendar date ranges."""

from datetime import date, datetime, timedelta
import re
from typing import Literal, Tuple


ScheduleScope = Literal["day", "week"]


def resolve_schedule_period(term: str, *, today: date) -> Tuple[ScheduleScope, date, date]:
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
        target = datetime.strptime(term, "%Y-%m-%d").date()
        return "day", target, target

    if re.fullmatch(r"\d{2}/\d{2}/\d{4}", term):
        target = datetime.strptime(term, "%d/%m/%Y").date()
        return "day", target, target

    raise ValueError(f"Unsupported schedule period: {term!r}")
