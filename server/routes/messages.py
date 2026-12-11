import json
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from server.database import db
from server.routes.conversations import owned_conversation
from server.security import authenticate
from server.services.chat_privacy import check_chat_input
from server.services.chatbot import generate_bot_response

router = APIRouter(prefix="/api/conversations", tags=["Messages"])


class MessageBody(BaseModel):
    text: str = ""
    language: Literal["vi", "en"] = "vi"


@router.post("/{conversation_id}/messages", status_code=201)
def send_message(conversation_id: str, body: MessageBody, student: dict = Depends(authenticate)):
    text = body.text.strip()
    if not text:
        message = "Message cannot be empty." if body.language == "en" else "Tin nhắn không được để trống."
        raise HTTPException(400, {"success": False, "message": message})
    owned_conversation(conversation_id, student)
    check_chat_input(text, body.language, identifiers=(student["mssv"], student["display_name"]))
    profile = db.one("SELECT id, mssv, display_name, faculty FROM students WHERE id = %s", (student["id"],))
    if profile is None:
        raise HTTPException(404, {"success": False, "message": "Không tìm thấy tài khoản."})
    user_result = db.execute("INSERT INTO messages (conversation_id, role, text, type) VALUES (%s, %s, %s, %s)",
                             (conversation_id, "user", text, "TEXT"))
    count = db.one("SELECT COUNT(*) AS count FROM messages WHERE conversation_id = %s AND role = 'user'", (conversation_id,))
    if count["count"] == 1:
        title = text[:50] + ("..." if len(text) > 50 else "")
        db.execute("UPDATE conversations SET title = %s WHERE id = %s", (title, conversation_id))
    reply = generate_bot_response(text, profile, body.language, portal_confirmed=bool(student["portal_confirmed"]))
    bot_result = db.execute(
        "INSERT INTO messages (conversation_id, role, text, type, data) VALUES (%s, %s, %s, %s, %s)",
        (conversation_id, "bot", reply["text"], reply["type"], json.dumps(reply["data"], ensure_ascii=False) if reply["data"] is not None else None),
    )
    db.execute("UPDATE conversations SET updated_at = CURRENT_TIMESTAMP WHERE id = %s", (conversation_id,))
    return {"success": True,
            "userMessage": {"id": user_result.lastrowid, "role": "user", "text": text, "type": "TEXT", "data": None},
            "botMessage": {"id": bot_result.lastrowid, "role": "bot", **reply}}
