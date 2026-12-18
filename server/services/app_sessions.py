"""Server-side lifetimes for the app, separate from Portal sessions."""

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from secrets import token_urlsafe

from fastapi import HTTPException, Request, Response

from server.database import db


COOKIE = "uth_session"
IDLE = timedelta(minutes=30)
STANDARD = timedelta(hours=8)
REMEMBERED = timedelta(days=30)
FALLBACK_WINDOW = timedelta(days=7)


def utc_now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


@dataclass(frozen=True)
class SessionLifetime:
    expires_at: datetime
    idle_expires_at: datetime | None


def session_lifetime(now, remember, fallback_deadline=None):
    expires_at = now + (REMEMBERED if remember else STANDARD)
    if fallback_deadline is not None:
        expires_at = min(expires_at, fallback_deadline)
    return SessionLifetime(expires_at, None if remember else min(expires_at, now + IDLE))


def require_app_request(request: Request):
    # Cross-origin forms cannot set this header. Browser scripts need allowed CORS.
    if request.method in {"POST", "PATCH", "PUT", "DELETE"} and request.headers.get("X-UTH-Request") != "1":
        raise HTTPException(403, {"success": False, "code": "request_header_required",
                                  "message": "Thiếu thông tin xác thực yêu cầu."})


def _cookie_hash(request):
    token = request.cookies.get(COOKIE)
    if token and len(token) == 43 and token.isascii():
        return sha256(token.encode("ascii")).digest()
    return None


def guest_context(token_hash):
    return sha256(token_hash).hexdigest()


def check_session_owner(request, student_id, token_hash):
    expected = request.headers.get("X-UTH-Student")
    owner = str(student_id) if student_id is not None else "guest"
    same_guest = student_id is None and expected == f"guest:{guest_context(token_hash)}"
    if expected and expected != owner and not same_guest:
        raise HTTPException(401, {"success": False, "code": "session_changed",
                                  "message": "Tài khoản đang đăng nhập đã thay đổi."})


def expired_session():
    return HTTPException(401, {"success": False, "code": "session_expired",
                               "message": "Phiên đã hết hạn. Vui lòng đăng nhập lại."})


def _set_cookie(request, response, token, max_age):
    response.set_cookie(
        COOKIE, token, httponly=True, secure=request.url.scheme == "https", samesite="lax", path="/api",
        max_age=max_age,
    )
    response.headers["Cache-Control"] = "no-store"


def issue_session(request, response, student_id, method, *, remember=False, deadline=None, connection=None):
    now = utc_now()
    lifetime = session_lifetime(now, remember, deadline)
    if lifetime.expires_at <= now:
        raise HTTPException(503, {"success": False, "code": "portal_unavailable",
                                  "message": "Không thể cấp phiên đăng nhập dự phòng.", "guestAvailable": True})
    previous = _cookie_hash(request)
    old = db.one(
        """SELECT student_id, login_method, LEAST(expires_at, COALESCE(idle_expires_at, expires_at)) AS deadline
           FROM app_sessions WHERE token_hash = %s FOR UPDATE""",
        (previous,), connection=connection,
    ) if previous else None
    if request.headers.get("X-UTH-Student"):
        if old is None or old["deadline"] <= now:
            raise expired_session()
        check_session_owner(request, old["student_id"], previous)
    token = token_urlsafe(32)
    token_hash = sha256(token.encode("ascii")).digest()
    db.execute(
        """INSERT INTO app_sessions (token_hash, student_id, login_method, portal_confirmed,
                                     created_at, expires_at, idle_expires_at)
           VALUES (%s, %s, %s, %s, %s, %s, %s)""",
        (token_hash, student_id, method, method == "portal",
         now, lifetime.expires_at, lifetime.idle_expires_at),
        connection=connection,
    )
    if old and old["login_method"] == "guest" and old["deadline"] > now and method != "guest":
        db.execute(
            "UPDATE guest_turns SET session_hash = %s, expires_at = %s WHERE session_hash = %s",
            (token_hash, old["deadline"], previous), connection=connection,
        )
    if previous:
        db.execute("DELETE FROM app_sessions WHERE token_hash = %s", (previous,), connection=connection)
    _set_cookie(request, response, token, int((lifetime.expires_at - now).total_seconds()) if remember else None)
    return token_hash


def read_session(request, *, activity=False):
    token_hash = _cookie_hash(request)
    if token_hash is None:
        raise HTTPException(401, {"success": False, "code": "session_required", "message": "Vui lòng đăng nhập."})
    now = utc_now()
    session = db.one(
        """SELECT a.token_hash, a.student_id AS id, a.login_method, a.portal_confirmed, a.expires_at, a.idle_expires_at,
                  s.mssv, s.display_name, s.faculty
           FROM app_sessions a LEFT JOIN students s ON s.id = a.student_id
           WHERE a.token_hash = %s AND a.expires_at > %s
             AND (a.idle_expires_at IS NULL OR a.idle_expires_at > %s)""",
        (token_hash, now, now),
    )
    if session is None:
        raise expired_session()
    check_session_owner(request, session["id"], token_hash)
    if activity and session["idle_expires_at"] is not None:
        result = db.execute(
            """UPDATE app_sessions SET idle_expires_at = GREATEST(idle_expires_at, LEAST(expires_at, %s))
               WHERE token_hash = %s AND expires_at > %s AND idle_expires_at > %s""",
            (now + IDLE, token_hash, now, now),
        )
        if result.rowcount != 1:
            raise expired_session()
    return session


def require_guest(session):
    if session["login_method"] != "guest":
        raise HTTPException(403, {"success": False, "code": "guest_session_required",
                                  "message": "Yêu cầu này dành cho phiên khách."})
    return session


def lock_session(request, *, connection):
    now = utc_now()
    token_hash = _cookie_hash(request)
    session = db.one(
        """SELECT token_hash, student_id AS id, login_method, portal_confirmed, created_at, expires_at, idle_expires_at
           FROM app_sessions WHERE token_hash = %s AND expires_at > %s
             AND (idle_expires_at IS NULL OR idle_expires_at > %s) FOR UPDATE""",
        (token_hash, now, now), connection=connection,
    )
    if session is None:
        raise expired_session()
    check_session_owner(request, session["id"], token_hash)
    return session


def confirm_portal_for_session(request, response, student_id, *, connection):
    session = lock_session(request, connection=connection)
    if session["id"] != student_id:
        raise expired_session()
    remembered = session["idle_expires_at"] is None
    expires_at = session["expires_at"]
    idle_expires_at = session["idle_expires_at"]
    if session["login_method"] == "fallback":
        expires_at = session_lifetime(session["created_at"], remembered).expires_at
        idle_expires_at = None if remembered else min(expires_at, utc_now() + IDLE)
        if remembered:
            _set_cookie(request, response, request.cookies[COOKIE], int((expires_at - utc_now()).total_seconds()))
    db.execute(
        """UPDATE app_sessions SET portal_confirmed = 1, login_method = 'portal', expires_at = %s,
                                   idle_expires_at = %s WHERE token_hash = %s""",
        (expires_at, idle_expires_at, session["token_hash"]), connection=connection,
    )
    return session["token_hash"]


def rotate_session(request, response, session, *, connection=None):
    now = utc_now()
    replacement = token_urlsafe(32)
    updated = db.execute(
        """UPDATE app_sessions SET token_hash = %s WHERE token_hash = %s
           AND expires_at > %s AND (idle_expires_at IS NULL OR idle_expires_at > %s)""",
        (sha256(replacement.encode("ascii")).digest(), session["token_hash"], now, now), connection=connection,
    )
    if updated.rowcount != 1:
        raise expired_session()
    max_age = None if session["idle_expires_at"] is not None else int((session["expires_at"] - now).total_seconds())
    _set_cookie(request, response, replacement, max_age)


def renew_remembered_session(request, response):
    session = read_session(request)
    if session["idle_expires_at"] is not None:
        raise HTTPException(403, {"success": False, "code": "remembered_session_required",
                                  "message": "Chỉ có thể làm mới phiên đã chọn ghi nhớ."})
    rotate_session(request, response, session)


def end_session(request, response):
    token_hash = _cookie_hash(request)
    if token_hash:
        expected_student = request.headers.get("X-UTH-Student")
        if expected_student:
            owner = db.one("SELECT student_id FROM app_sessions WHERE token_hash = %s", (token_hash,))
            if owner:
                check_session_owner(request, owner["student_id"], token_hash)
        db.execute("DELETE FROM app_sessions WHERE token_hash = %s", (token_hash,))
    response.delete_cookie(COOKIE, path="/api", secure=request.url.scheme == "https", httponly=True, samesite="lax")
    response.headers["Cache-Control"] = "no-store"


def purge_expired_sessions():
    now = utc_now()
    db.execute("DELETE FROM portal_cache WHERE delete_at <= %s", (now,))
    db.execute("DELETE FROM app_sessions WHERE expires_at <= %s OR idle_expires_at <= %s", (now, now))
    db.execute("DELETE FROM guest_turns WHERE expires_at <= %s", (now,))
    db.execute("DELETE FROM app_password_sync WHERE expires_at <= %s", (now,))
