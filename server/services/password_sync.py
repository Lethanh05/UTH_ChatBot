"""Single-use consent after fresh Portal credential verification."""

from fastapi import HTTPException

from server.database import db
from server.services.app_sessions import expired_session, lock_session, rotate_session


def prepare_password_sync(student_id, session_hash, candidate_hash, *, connection):
    # Account writes are serialized by the students row. A newer verification supersedes older consent.
    db.execute("DELETE FROM app_password_sync WHERE student_id = %s", (student_id,), connection=connection)
    if candidate_hash is None:
        return
    db.execute(
        """INSERT INTO app_password_sync (student_id, session_hash, candidate_hash, expires_at)
           VALUES (%s, %s, %s, UTC_TIMESTAMP(6) + INTERVAL 5 MINUTE)""",
        (student_id, session_hash, candidate_hash), connection=connection,
    )
    db.execute(
        "DELETE FROM app_sessions WHERE student_id = %s AND login_method = 'fallback'",
        (student_id,), connection=connection,
    )


def password_sync_status(session):
    row = db.one(
        """SELECT p.fallback_enabled, s.student_id AS pending
           FROM student_portal_access p LEFT JOIN app_password_sync s ON s.student_id = p.student_id
               AND s.session_hash = %s AND s.expires_at > UTC_TIMESTAMP(6)
               AND p.session_token IS NOT NULL AND p.session_expires_at > UTC_TIMESTAMP(6)
           WHERE p.student_id = %s""",
        (session["token_hash"], session["id"]),
    )
    required = bool(row and not row["fallback_enabled"])
    return {"passwordSyncRequired": required,
            "passwordSyncPending": bool(required and session["portal_confirmed"] and row["pending"] is not None)}


def complete_password_sync(request, response, student_id, confirm):
    with db.transaction() as connection:
        db.one("SELECT id FROM students WHERE id = %s FOR UPDATE", (student_id,), connection=connection)
        session = lock_session(request, connection=connection)
        if session["id"] != student_id:
            raise expired_session()
        if confirm:
            candidate = db.one(
                """SELECT s.candidate_hash FROM app_password_sync s
                   JOIN student_portal_access p ON p.student_id = s.student_id
                   WHERE s.student_id = %s AND s.session_hash = %s AND s.expires_at > UTC_TIMESTAMP(6)
                     AND p.session_token IS NOT NULL AND p.session_expires_at > UTC_TIMESTAMP(6)
                     AND p.fallback_enabled = 0 FOR UPDATE""",
                (student_id, session["token_hash"]), connection=connection,
            )
            if not session["portal_confirmed"] or not candidate:
                raise HTTPException(409, {"success": False, "code": "password_sync_expired",
                                          "message": "Vui lòng xác thực lại Portal trước khi đồng bộ mật khẩu."})
            db.execute("UPDATE students SET app_password_hash = %s, password = NULL WHERE id = %s",
                       (candidate["candidate_hash"], student_id), connection=connection)
            db.execute("UPDATE student_portal_access SET fallback_enabled = 1 WHERE student_id = %s",
                       (student_id,), connection=connection)
            db.execute("DELETE FROM app_sessions WHERE student_id = %s AND token_hash <> %s",
                       (student_id, session["token_hash"]), connection=connection)
        db.execute("DELETE FROM app_password_sync WHERE student_id = %s AND session_hash = %s",
                   (student_id, session["token_hash"]), connection=connection)
        if confirm:
            rotate_session(request, response, session, connection=connection)
