"""Translate class-schedule questions using only local calendar context."""

from dataclasses import dataclass
from datetime import timedelta
import re
from typing import Literal
import unicodedata

from server.services.schedule_dates import SchedulePeriod, parse_iso_date, period_for_date, resolve_schedule_period, vietnam_today


EXAM = re.compile(r"\b(?:lich thi|thoi khoa bieu thi|exam schedule|exam timetable|when (?:is|are) (?:my|the) exams?)\b")
CLASSES = re.compile(
    r"\b(?:lich hoc|thoi khoa bieu|(?:my|class|study) schedule|timetable|schedule (?:this|next|last) week"
    r"|what classes do i have|do i have (?:any )?classes)\b"
)
RELATIVE = {
    "hom qua": "yesterday", "yesterday": "yesterday", "hom nay": "today", "today": "today",
    "ngay mai": "tomorrow", "mai": "tomorrow", "tomorrow": "tomorrow", "tuan nay": "this_week",
    "this week": "this_week", "tuan sau": "next_week", "next week": "next_week",
    "tuan truoc": "last_week", "last week": "last_week",
}
TIME_TERM = re.compile(r"\b(?:" + "|".join(RELATIVE) + r")\b")
DATE_TERM = re.compile(
    r"(?<![\w/-])(?:ngay )?(?:\d{4}-\d{1,2}-\d{1,2}|\d{1,2}/\d{1,2}(?:/\d{2,4})?"
    r"|\d{1,2}[-.]\d{1,2}[-.]\d{4}|\d{1,2} thang \d{1,2}(?: nam \d{2,4})?)(?![\w/-])"
)
WEEKDAYS = {
    "thu hai": 0, "thu 2": 0, "monday": 0, "thu ba": 1, "thu 3": 1, "tuesday": 1,
    "thu tu": 2, "thu 4": 2, "wednesday": 2, "thu nam": 3, "thu 5": 3, "thursday": 3,
    "thu sau": 4, "thu 6": 4, "friday": 4, "thu bay": 5, "thu 7": 5, "saturday": 5,
    "chu nhat": 6, "sunday": 6,
}
WEEKDAY_TERM = re.compile(r"\b(?:" + "|".join(WEEKDAYS) + r")\b")
CLASS_QUESTION = re.compile(r"(?:(?:minh|toi|em) )?(?:co hoc khong|hoc mon gi|hoc gi|hoc luc may gio|hoc may gio|hoc o dau|co tiet nao)")
FOLLOW_UP = re.compile(r"(?:(?:con|the|vay|roi|vao|and|what about|how about|on|ngay|thi sao)(?:\s+|$))*")


@dataclass(frozen=True)
class ScheduleQuery:
    kind: Literal["classes", "exam", "clarify", "invalid"]
    period: SchedulePeriod | None = None
    weekday: int | None = None

    def context(self):
        if self.kind == "exam":
            return None
        if self.period is not None:
            return {"scope": self.period.scope, "start": self.period.start.isoformat()}
        return {"weekday": self.weekday}


def schedule_query(message, *, context=None, today=None):
    lower = unicodedata.normalize("NFKD", message.casefold().replace("đ", "d"))
    lower = " ".join("".join(char for char in lower if not unicodedata.combining(char)).split())
    if EXAM.search(lower):
        return ScheduleQuery("exam")

    dates = set(DATE_TERM.findall(lower))
    weekdays = {WEEKDAYS[term] for term in WEEKDAY_TERM.findall(lower)}
    relative_terms = {RELATIVE[term] for term in TIME_TERM.findall(lower)}
    has_time = dates or weekdays or relative_terms
    short_followup = timed_question = lone_weekday = False
    if has_time:
        remaining = DATE_TERM.sub("", lower)
        remaining = WEEKDAY_TERM.sub("", TIME_TERM.sub("", remaining))
        remaining = " ".join(remaining.split()).strip(" ?!.:,-")
        short_followup = context is not None and FOLLOW_UP.fullmatch(remaining) is not None
        timed_question = CLASS_QUESTION.fullmatch(remaining) is not None
        lone_weekday = bool(weekdays and not (dates or relative_terms or remaining))
    if not (CLASSES.search(lower) or timed_question or short_followup or lone_weekday):
        return None
    if any(len(values) > 1 for values in (dates, weekdays, relative_terms)):
        return ScheduleQuery("clarify")

    today = today if today is not None else vietnam_today()
    weekday = next(iter(weekdays), None)
    relative = next(iter(relative_terms), None)
    try:
        if dates:
            term = next(iter(dates)).removeprefix("ngay ")
            if " thang " in term:
                term = "/".join(re.split(r" thang | nam ", term))
            elif re.fullmatch(r"\d{1,2}[-.]\d{1,2}[-.]\d{4}", term):
                term = re.sub(r"[-.]", "/", term)
            if "/" in term and len(term.rsplit("/", 1)[-1]) != 4:
                return ScheduleQuery("clarify")
            period = SchedulePeriod(*resolve_schedule_period(term, today=today))
            if relative:
                claimed_period = SchedulePeriod(*resolve_schedule_period(relative, today=today))
                if not claimed_period.start <= period.start <= claimed_period.end:
                    return ScheduleQuery("clarify")
            if weekday is not None and period.start.weekday() != weekday:
                return ScheduleQuery("clarify")
            return ScheduleQuery("classes", period)

        if relative:
            period = SchedulePeriod(*resolve_schedule_period(relative, today=today))
            if period.scope == "week":
                if weekday is None and short_followup:
                    weekday = context.get("weekday")
                if weekday is not None:
                    period = period_for_date(period.start + timedelta(days=weekday), "day")
            elif weekday is not None and period.start.weekday() != weekday:
                return ScheduleQuery("clarify")
            return ScheduleQuery("classes", period)

        if context and context.get("start"):
            anchor = parse_iso_date(context["start"])
            if weekday is not None:
                week = period_for_date(anchor, "week")
                return ScheduleQuery("classes", period_for_date(week.start + timedelta(days=weekday), "day"))
            return ScheduleQuery("classes", period_for_date(anchor, context["scope"]))

        if weekday is not None:
            return ScheduleQuery("clarify", weekday=weekday)
        return ScheduleQuery("classes", period_for_date(today, "week"))
    except (ValueError, OverflowError):
        return ScheduleQuery("invalid")
