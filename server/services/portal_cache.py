"""Per-student read-through cache. All stored timestamps are UTC."""
import hmac
import json
import os
from datetime import datetime, timedelta, timezone

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from fastapi import HTTPException

from server.config import settings
from server.database import db
from server.services import portal_maintenance
from server.services.schedule_dates import period_for_date, vietnam_today

YEAR = timedelta(days=365)
REFRESH_INTERVAL = timedelta(seconds=30)


def utc_now():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def schedule_ttl(period):
    today = vietnam_today()
    if period.end < today:
        return YEAR
    if period.scope == "day":
        if period.start == today:
            return timedelta(minutes=30)
        if (period.start - today).days == 1:
            return timedelta(hours=2)
    return timedelta(hours=2 if period.start <= today else 12)


def _cipher():
    key = hmac.digest(settings.encryption_key.encode(), b"UTH Portal cache v1", "sha256")
    return AESGCM(key)


def _aad(student_id, resource, fetched):
    return f"{student_id}:{resource}:{fetched.isoformat()}".encode()


def _decode(row, student_id, resource, now):
    if not row or not row["payload"] or row["delete_at"] <= now:
        return None
    sealed, fetched = row["payload"], row["fetched_at"]
    if not fetched or fetched > now or now - fetched >= YEAR:
        return None
    try:
        raw = _cipher().decrypt(sealed[:12], sealed[12:], _aad(student_id, resource, fetched))
        return json.loads(raw)
    except (InvalidTag, ValueError):
        return None


def _week_for_day(student_id, source, day, now, connection):
    monday = period_for_date(day, "week").start
    key = f"{source}:week:{monday}"
    row = db.one("SELECT * FROM portal_cache WHERE student_id=%s AND resource=%s",
                 (student_id, key), connection=connection)
    week = _decode(row, student_id, key, now)
    if not week:
        return None
    expected = day.strftime("%d/%m/%Y")
    rows = []
    for item in week["schedule"]:
        try:
            actual = datetime.strptime(item["ngay_hoc"], "%d/%m/%Y").date()
        except (KeyError, ValueError, TypeError):
            return None
        if not 0 <= (actual - monday).days < 7:
            return None
        if actual == day:
            if not item.get("thoi_gian"):
                return None
            rows.append(item)
    return row["fetched_at"], {"date": expected, "scope": "day", "schedule": rows}


def _result(data, fetched, state):
    return {**data, "fetchedAt": fetched.replace(tzinfo=timezone.utc).isoformat(), "cacheState": state}


def lookup(student_id, resource, ttl, fetch, *, refresh=False, day=None):
    """A missing fetch callback means an authenticated, cache-only fallback session."""
    error = None
    maintenance = portal_maintenance.active()
    if maintenance:
        fetch = None
    with db.transaction() as connection:
        params = (student_id, resource)
        if fetch is not None:
            # Serialize only requests for the same student and key, including first misses.
            db.execute("""INSERT INTO portal_cache (student_id, resource, delete_at)
                          VALUES (%s, %s, UTC_TIMESTAMP(6) + INTERVAL 1 MINUTE)
                          ON DUPLICATE KEY UPDATE resource=resource""", params, connection=connection)
        row = db.one("SELECT * FROM portal_cache WHERE student_id=%s AND resource=%s",
                     params, connection=connection)
        now = utc_now()
        data = _decode(row, student_id, resource, now)
        fetched = row["fetched_at"] if data is not None else None
        if day is not None:
            week = _week_for_day(student_id, resource.split(":")[0], day, now, connection)
            if week and (not fetched or week[0] > fetched):
                fetched, data = week
        if fetch is None:
            if data is None:
                if maintenance:
                    raise portal_maintenance.unavailable()
                raise HTTPException(403, {"success": False, "code": "portal_cache_miss",
                                          "message": "Chưa có dữ liệu đã lưu cho yêu cầu này."})
            return _result(data, fetched, "fallback")
        if row["retry_after"] and now < row["retry_after"]:
            if data is not None:
                return _result(data, fetched, "stale")
            raise HTTPException(503, "Portal tạm thời chưa khả dụng.")
        if data is not None and now - fetched < ttl and (not refresh or now - fetched < REFRESH_INTERVAL):
            return _result(data, fetched, "cached")
        try:
            data_new = fetch()
        except HTTPException as exc:
            if exc.status_code not in (502, 503, 504, 429):
                raise
            error = exc
            now = utc_now()
            db.execute("UPDATE portal_cache SET retry_after=%s WHERE student_id=%s AND resource=%s",
                       (now + REFRESH_INTERVAL, *params), connection=connection)
            if data is not None and now - fetched < YEAR:
                return _result(data, fetched, "stale")
        else:
            fetched = utc_now()
            nonce = os.urandom(12)
            raw = json.dumps(data_new, ensure_ascii=False, allow_nan=False).encode()
            sealed = nonce + _cipher().encrypt(nonce, raw, _aad(student_id, resource, fetched))
            db.execute("""UPDATE portal_cache SET payload=%s, fetched_at=%s, delete_at=%s, retry_after=NULL
                          WHERE student_id=%s AND resource=%s""",
                       (sealed, fetched, fetched + YEAR, *params), connection=connection)
            return _result(data_new, fetched, "live")
    # Commit the short failure cooldown even when there is no usable snapshot.
    raise error
