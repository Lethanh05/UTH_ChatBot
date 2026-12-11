"""Let the model propose a date, while the backend controls lookup and access."""

from datetime import timedelta
import json
import re

from server.services.ai_provider import ask_model
from server.services.chat_privacy import OTHER_ACCOUNT, normalized_chat_text
from server.services.schedule_dates import SchedulePeriod, parse_iso_date, period_for_date, resolve_schedule_period, vietnam_today
from server.services.schedule_intent import DATE_TERM, TIME_TERM, WEEKDAY_TERM, ScheduleQuery, schedule_query


LOOKUP_SCHEDULE = {
    "name": "lookup_class_schedule",
    "description": "Propose a day or week of classes for the current account. Never pass a student identifier.",
    "parameters": {
        "type": "object",
        "properties": {
            "period": {"type": "string", "description": "today, tomorrow, yesterday, this_week, next_week, last_week, context_week, or YYYY-MM-DD"},
            "weekday": {"type": "integer", "description": "Optional with a week period: Monday=0 through Sunday=6"},
        },
        "required": ["period"],
        "additionalProperties": False,
    },
}

PERSONAL_SUBJECT = re.compile(r"\b(?:minh|toi|em|i|my)\b")
CLASS_WORDING = re.compile(
    r"\b(?:len truong|vao lop|di hoc|mon nao|tiet nao|mon phai hoc|buoi hoc|gio len lop|"
    r"any lectures|campus|classes|what (?:period|course)|attend (?:class|a lecture))\b"
)
FOLLOWUP_WORDING = re.compile(r"^(?:con|the|vay|roi|and|what about|how about)\b")


def may_need_schedule_tool(question, context=None):
    text = normalized_chat_text(question)
    return not OTHER_ACCOUNT.search(text) and bool(CLASS_WORDING.search(text)) and (
        bool(PERSONAL_SUBJECT.search(text)) or (context is not None and bool(FOLLOWUP_WORDING.search(text)))
    )


def _safe_context(context):
    if not isinstance(context, dict):
        return {}
    scope, start, weekday = context.get("scope"), context.get("start"), context.get("weekday")
    if scope in ("day", "week") and isinstance(start, str):
        try:
            return {"scope": scope, "start": parse_iso_date(start).isoformat()}
        except ValueError:
            return {}
    if type(weekday) is int and 0 <= weekday <= 6:
        return {"weekday": weekday}
    return {}


def _read_proposal(calls, context, today):
    if len(calls) != 1 or not isinstance(calls[0], dict) or calls[0].get("name") != LOOKUP_SCHEDULE["name"]:
        return None
    args = calls[0].get("args")
    if not isinstance(args, dict) or args.keys() - {"period", "weekday"}:
        return None
    period = args.get("period")
    weekday = args.get("weekday")
    if not isinstance(period, str) or not period or len(period) > 16:
        return None
    if "weekday" in args and (type(weekday) is not int or not 0 <= weekday <= 6):
        return None
    try:
        if period == "context_week":
            if "start" not in context:
                return None
            result = period_for_date(parse_iso_date(context["start"]), "week")
        else:
            if period not in {"today", "tomorrow", "yesterday", "this_week", "next_week", "last_week"}:
                period = parse_iso_date(period).isoformat()
            result = SchedulePeriod(*resolve_schedule_period(period, today=today))
        if weekday is None and result.scope == "week":
            weekday = context.get("weekday")
        if weekday is not None:
            if result.scope != "week":
                return None
            result = period_for_date(result.start + timedelta(days=weekday), "day")
        return ScheduleQuery("classes", result)
    except (ValueError, OverflowError):
        return None


def propose_schedule(question, context):
    today = vietnam_today()
    context = _safe_context(context)
    prompt = (
        "Identify the date or week for a request about the user's own classes. "
        "Use the declared function only for a class schedule, never for exams, records, or another person. "
        "If the date is ambiguous, do not call the tool. Use the supplied Vietnam calendar date and prior date context.\n"
        + json.dumps({"today_in_vietnam": today.isoformat(), "calendar_context": context, "question": question}, ensure_ascii=False)
    )
    proposal = _read_proposal(ask_model(prompt, tool=LOOKUP_SCHEDULE).calls, context, today)
    # If the user wrote an explicit local date expression, it must agree with the proposal.
    normalized = normalized_chat_text(question)
    if proposal and any(pattern.search(normalized) for pattern in (DATE_TERM, TIME_TERM, WEEKDAY_TERM)):
        expected = schedule_query(f"Lịch học {question}", context=context or None, today=today)
        if expected and expected.period != proposal.period:
            return None
    return proposal
