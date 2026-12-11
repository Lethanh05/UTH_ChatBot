import json
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from server.database import db
from server.routes.conversations import owned_conversation
from server.security import authenticate
from server.services.chat_privacy import check_chat_input
from server.services.chatbot import generate_bot_response, generate_schedule_response
from server.services.schedule_intent import schedule_query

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
    identifiers = (student["mssv"], student["display_name"])
    with db.transaction() as connection:
        owned_conversation(conversation_id, student, connection=connection)
        check_chat_input(text, body.language, identifiers=identifiers)
        previous = db.one(
            "SELECT id, schedule_context FROM messages WHERE conversation_id = %s AND role = 'user' ORDER BY id DESC LIMIT 1",
            (conversation_id,), connection=connection,
        )
        stored_context = previous["schedule_context"] if previous else None
        context = json.loads(stored_context) if isinstance(stored_context, str) else stored_context
        query = schedule_query(text, context=context)
        next_context = query.context() if query else None
        user_result = db.execute(
            "INSERT INTO messages (conversation_id, role, text, type, schedule_context) VALUES (%s, 'user', %s, 'TEXT', %s)",
            (conversation_id, text, json.dumps(next_context) if next_context is not None else None), connection=connection,
        )
        if previous is None:
            title = text[:50] + ("..." if len(text) > 50 else "")
            db.execute("UPDATE conversations SET title = %s WHERE id = %s", (title, conversation_id), connection=connection)

    if query:
        reply = generate_schedule_response(query, body.language, student_id=student["id"],
                                           portal_confirmed=bool(student["portal_confirmed"]))
    else:
        reply = generate_bot_response(text, body.language, mssv=student["mssv"],
                                      display_name=student["display_name"], faculty=student["faculty"])
    bot_result = db.execute(
        "INSERT INTO messages (conversation_id, role, text, type, data) VALUES (%s, %s, %s, %s, %s)",
        (conversation_id, "bot", reply["text"], reply["type"], json.dumps(reply["data"], ensure_ascii=False) if reply["data"] is not None else None),
    )
    db.execute("UPDATE conversations SET updated_at = CURRENT_TIMESTAMP WHERE id = %s", (conversation_id,))
    return {"success": True,
            "userMessage": {"id": user_result.lastrowid, "role": "user", "text": text, "type": "TEXT", "data": None},
            "botMessage": {"id": bot_result.lastrowid, "role": "bot", **reply}}
