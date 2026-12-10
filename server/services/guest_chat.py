"""Temporary chat with an explicit, session-bound transfer to account history."""

from fastapi import HTTPException

from server.database import db
from server.services.app_sessions import expired_session, lock_session, require_guest


MAX_TURNS = 40


def guest_messages(request):
    with db.transaction() as connection:
        session = require_guest(lock_session(request, connection=connection))
        return db.all(
            "SELECT id, question AS text, answer FROM guest_turns WHERE session_hash = %s ORDER BY id",
            (session["token_hash"],), connection=connection,
        )


def save_guest_turn(request, question, answer):
    with db.transaction() as connection:
        session = require_guest(lock_session(request, connection=connection))
        token_hash = session["token_hash"]
        count = db.one("SELECT COUNT(*) AS total FROM guest_turns WHERE session_hash = %s",
                       (token_hash,), connection=connection)["total"]
        if count >= MAX_TURNS:
            raise HTTPException(409, {"success": False, "code": "guest_chat_full",
                                      "message": "Hội thoại khách đã đủ 40 lượt. Bạn có thể đăng nhập để lưu hoặc xóa hội thoại."})
        saved = db.execute("INSERT INTO guest_turns (session_hash, question, answer) VALUES (%s, %s, %s)",
                           (token_hash, question, answer), connection=connection)
        return saved.lastrowid


def clear_guest_messages(request):
    with db.transaction() as connection:
        session = require_guest(lock_session(request, connection=connection))
        db.execute("DELETE FROM guest_turns WHERE session_hash = %s", (session["token_hash"],), connection=connection)


def guest_transfer_pending(session):
    return bool(session["portal_confirmed"] and db.one(
        "SELECT id FROM guest_turns WHERE session_hash = %s AND expires_at > UTC_TIMESTAMP(6) LIMIT 1",
        (session["token_hash"],),
    ))


def complete_guest_transfer(request, student_id, save, language):
    with db.transaction() as connection:
        db.one("SELECT id FROM students WHERE id = %s FOR UPDATE", (student_id,), connection=connection)
        session = lock_session(request, connection=connection)
        if session["id"] != student_id:
            raise expired_session()
        if save and not session["portal_confirmed"]:
            raise HTTPException(403, {"success": False, "code": "guest_transfer_requires_portal",
                                      "message": "Hãy xác thực Portal trước khi lưu hội thoại khách."})
        token_hash = session["token_hash"]
        turns = db.all(
            """SELECT question, answer FROM guest_turns
               WHERE session_hash = %s AND expires_at > UTC_TIMESTAMP(6) ORDER BY id FOR UPDATE""",
            (token_hash,), connection=connection,
        ) if save else []
        conversation_id = None
        if turns:
            title = "Guest conversation" if language == "en" else "Hội thoại từ phiên khách"
            conversation_id = db.execute(
                "INSERT INTO conversations (student_id, title) VALUES (%s, %s)",
                (student_id, title), connection=connection,
            ).lastrowid
            values = [(conversation_id, role, text) for turn in turns
                      for role, text in (("user", turn["question"]), ("bot", turn["answer"]))]
            placeholders = ", ".join(["(%s, %s, %s)"] * len(values))
            db.execute(f"INSERT INTO messages (conversation_id, role, text) VALUES {placeholders}",
                       tuple(item for value in values for item in value), connection=connection)
        db.execute("DELETE FROM guest_turns WHERE session_hash = %s", (token_hash,), connection=connection)
        return conversation_id
