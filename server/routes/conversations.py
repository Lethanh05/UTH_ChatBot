import json
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from server.database import db
from server.security import authenticate

router = APIRouter(prefix="/api/conversations", tags=["Conversations"])


def owned_conversation(conversation_id: str, student: dict, *, connection=None):
    lock = " FOR UPDATE" if connection is not None else ""
    row = db.one("SELECT * FROM conversations WHERE id = %s AND student_id = %s" + lock,
                 (conversation_id, student["id"]), connection=connection)
    if row is None:
        raise HTTPException(404, {"success": False, "message": "Không tìm thấy cuộc hội thoại."})
    return row


@router.get("")
def list_conversations(student: dict = Depends(authenticate)):
    rows = db.all(
        """SELECT c.id, c.title, c.is_pinned, c.pinned_at, c.created_at, c.updated_at,
            (SELECT COUNT(*) FROM messages WHERE conversation_id = c.id) as message_count
           FROM conversations c WHERE c.student_id = %s
           ORDER BY c.is_pinned DESC, c.pinned_at DESC, c.updated_at DESC""", (student["id"],),
    )
    return {"success": True, "conversations": rows}


class ConversationBody(BaseModel):
    language: Literal["vi", "en"] = "vi"


@router.post("", status_code=201)
def create_conversation(body: ConversationBody = ConversationBody(), student: dict = Depends(authenticate)):
    title = "New conversation" if body.language == "en" else "Đoạn chat mới"
    result = db.execute("INSERT INTO conversations (student_id, title) VALUES (%s, %s)", (student["id"], title))
    conversation_id = result.lastrowid
    profile = db.one("SELECT display_name, faculty FROM students WHERE id = %s", (student["id"],)) or {}
    name = profile.get("display_name") or student.get("display_name") or ("there" if body.language == "en" else "bạn")
    faculty = profile.get("faculty") or student.get("faculty")
    if body.language == "en":
        welcome = (f"Hello {name}! I’m the UTH student assistant. I see that you’re in {faculty}. How can I help?"
                   if faculty else f"Hello {name}! I’m the UTH student assistant. How can I help?")
    else:
        welcome = (f"Chào {name}! Mình là trợ lý ảo UTH. Mình đã nhận diện bạn thuộc ngành {faculty}. Bạn cần hỗ trợ gì?"
                   if faculty else f"Chào {name}! Mình là trợ lý ảo UTH. Bạn cần hỗ trợ gì?")
    db.execute("INSERT INTO messages (conversation_id, role, text, type) VALUES (%s, %s, %s, %s)",
               (conversation_id, "bot", welcome, "TEXT"))
    return {"success": True, "message": "Conversation created." if body.language == "en" else "Đã tạo đoạn chat mới!",
            "conversation": db.one("SELECT * FROM conversations WHERE id = %s", (conversation_id,))}


@router.get("/{conversation_id}")
def get_conversation(conversation_id: str, student: dict = Depends(authenticate)):
    conversation = owned_conversation(conversation_id, student)
    messages = db.all(
        "SELECT id, role, text, type, data, created_at FROM messages WHERE conversation_id = %s ORDER BY created_at ASC, id ASC",
        (conversation_id,),
    )
    for message in messages:
        if isinstance(message.get("data"), str):
            message["data"] = json.loads(message["data"])
    return {"success": True, "conversation": conversation, "messages": messages}


@router.delete("/{conversation_id}")
def delete_conversation(conversation_id: str, student: dict = Depends(authenticate)):
    owned_conversation(conversation_id, student)
    db.execute("DELETE FROM conversations WHERE id = %s", (conversation_id,))
    return {"success": True, "message": "Đã xóa cuộc hội thoại."}


class TitleBody(BaseModel):
    title: str = ""


@router.patch("/{conversation_id}/title")
def rename_conversation(conversation_id: str, body: TitleBody, student: dict = Depends(authenticate)):
    title = body.title.strip()[:120]
    if not title:
        raise HTTPException(400, {"success": False, "message": "Tên cuộc hội thoại không được để trống."})
    owned_conversation(conversation_id, student)
    db.execute("UPDATE conversations SET title = %s WHERE id = %s", (title, conversation_id))
    updated = db.one("SELECT id, title, is_pinned, pinned_at, created_at, updated_at FROM conversations WHERE id = %s", (conversation_id,))
    return {"success": True, "message": "Đổi tên cuộc hội thoại thành công.", "conversation": updated}


class PinBody(BaseModel):
    isPinned: bool = False


@router.patch("/{conversation_id}/pin")
def pin_conversation(conversation_id: str, body: PinBody, student: dict = Depends(authenticate)):
    owned_conversation(conversation_id, student)
    pinned = int(body.isPinned)
    db.execute("UPDATE conversations SET is_pinned = %s, pinned_at = CASE WHEN %s = 1 THEN CURRENT_TIMESTAMP ELSE NULL END WHERE id = %s",
               (pinned, pinned, conversation_id))
    updated = db.one("SELECT id, title, is_pinned, pinned_at, created_at, updated_at FROM conversations WHERE id = %s", (conversation_id,))
    return {"success": True, "message": "Đã ghim cuộc hội thoại." if pinned else "Đã bỏ ghim cuộc hội thoại.",
            "conversation": updated}
