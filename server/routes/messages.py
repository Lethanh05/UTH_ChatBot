import json
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from server.database import db
from server.services import portal_maintenance
from server.routes.conversations import owned_conversation
from server.security import authenticate
from server.services.academic_records import academic_record_reply, summary_topic, wants_refresh
from server.services.ai_provider import AIUnavailable
from server.services.chat_privacy import check_chat_input
from server.services.chatbot import (
    ai_failure_message, generate_bot_response, generate_schedule_response, is_profile_query,
    source_note, summary_reply, text_response,
)
from server.services.portal_access import active_portal_session, get_profile_for_student
from server.services.schedule_intent import ScheduleQuery, schedule_query
from server.services.schedule_tools import may_need_schedule_tool, propose_schedule
from server.services.study import StudyMode, is_study_follow_up, screened_study_context

router = APIRouter(prefix="/api/conversations", tags=["Messages"])


class MessageBody(BaseModel):
    text: str = ""
    language: Literal["vi", "en"] = "vi"
    study_mode: StudyMode = "auto"


def previous_study_context(conversation_id, user_message_id, language, identifiers, *, connection):
    turn = db.one(
        """SELECT question.text AS question, answer.text AS answer,
                  JSON_UNQUOTE(JSON_EXTRACT(answer.data, '$.study.mode')) AS mode
           FROM messages question JOIN messages answer ON answer.conversation_id = question.conversation_id
           WHERE question.id = %s AND question.conversation_id = %s AND question.role = 'user' AND answer.role = 'bot'
             AND JSON_UNQUOTE(JSON_EXTRACT(answer.data, '$.study.userMessageId')) = %s
           ORDER BY answer.id DESC LIMIT 1""",
        (user_message_id, conversation_id, str(user_message_id)), connection=connection,
    )
    if turn:
        return screened_study_context(**turn, language=language, identifiers=identifiers)
    return None


def model_schedule_reply(text, language, context, student, message_id):
    english = language == "en"
    if not student["portal_confirmed"] or not active_portal_session(student["id"]):
        return text_response("Verify your UTH Portal account before checking your schedule." if english
                             else "Bạn cần xác thực tài khoản Portal trước khi xem lịch học.")
    try:
        proposal = propose_schedule(text, context)
    except AIUnavailable as error:
        alternative = ("You can choose a day or week on the Class schedule page." if english
                       else "Bạn vẫn có thể chọn ngày hoặc tuần trên trang Lịch học.")
        return text_response(f"{ai_failure_message(error, language)} {alternative}")
    if proposal is None:
        proposal = ScheduleQuery("clarify")
    else:
        db.execute("UPDATE messages SET schedule_context = %s WHERE id = %s",
                   (json.dumps(proposal.context()), message_id))
    return generate_schedule_response(proposal, language, student_id=student["id"], portal_confirmed=True,
                                      refresh=wants_refresh(text))


@router.post("/{conversation_id}/messages", status_code=201)
def send_message(conversation_id: str, body: MessageBody, student: dict = Depends(authenticate)):
    text = body.text.strip()
    if not text:
        message = "Message cannot be empty." if body.language == "en" else "Tin nhắn không được để trống."
        raise HTTPException(400, {"success": False, "message": message})
    identifiers = (student["mssv"], student["display_name"])
    study_context = None
    with db.transaction() as connection:
        owned_conversation(conversation_id, student, connection=connection)
        check_chat_input(text, body.language, identifiers=identifiers)
        previous = db.one(
            "SELECT id, schedule_context FROM messages WHERE conversation_id = %s AND role = 'user' ORDER BY id DESC LIMIT 1",
            (conversation_id,), connection=connection,
        )
        stored_context = previous["schedule_context"] if previous else None
        context = json.loads(stored_context) if isinstance(stored_context, str) else stored_context
        academic_reply = academic_record_reply(text, body.language)
        query = None if academic_reply else schedule_query(text, context=context)
        needs_tool = not academic_reply and not query and may_need_schedule_tool(text, context)
        if previous and not academic_reply and not query and not needs_tool and is_study_follow_up(text):
            study_context = previous_study_context(conversation_id, previous["id"], body.language, identifiers,
                                                   connection=connection)
        next_context = query.context() if query else ((context or {}) if needs_tool else None)
        user_result = db.execute(
            "INSERT INTO messages (conversation_id, role, text, type, schedule_context) VALUES (%s, 'user', %s, 'TEXT', %s)",
            (conversation_id, text, json.dumps(next_context) if next_context is not None else None), connection=connection,
        )
        if previous is None:
            title = text[:50] + ("..." if len(text) > 50 else "")
            db.execute("UPDATE conversations SET title = %s WHERE id = %s", (title, conversation_id), connection=connection)

    topic = summary_topic(text)
    refresh = wants_refresh(text)
    profile = None
    if topic:
        reply = text_response(summary_reply(student, topic, body.language, refresh))
    elif academic_reply:
        reply = text_response(portal_maintenance.notice(body.language) if portal_maintenance.active() else academic_reply)
    elif query:
        reply = generate_schedule_response(query, body.language, student_id=student["id"],
                                           portal_confirmed=bool(student["portal_confirmed"]),
                                           fallback=student["login_method"] == "fallback", refresh=refresh)
    elif needs_tool:
        reply = model_schedule_reply(text, body.language, context, student, user_result.lastrowid)
    else:
        if is_profile_query(text) and (student["portal_confirmed"] or student["login_method"] == "fallback"):
            try:
                profile = get_profile_for_student(student["id"], student["mssv"],
                                                  fallback=student["login_method"] == "fallback", refresh=refresh)
            except HTTPException:
                # Local account details remain available independently of the Portal profile.
                pass
        reply = generate_bot_response(text, body.language, mssv=student["mssv"],
                                      display_name=(profile or {}).get("display_name", student["display_name"]),
                                      faculty=(profile or {}).get("faculty", student["faculty"]),
                                      study_mode=body.study_mode, study_context=study_context,
                                      user_message_id=user_result.lastrowid)
        if profile:
            reply["text"] += source_note(profile, body.language == "en")
    saved_text = reply["text"]
    if profile:
        saved_text = "Ask again to view your profile." if body.language == "en" else "Hỏi lại để xem hồ sơ của bạn."
    elif topic:
        saved_text = ("Ask again to view your current academic summary." if body.language == "en"
                      else "Hỏi lại để xem tổng quan học tập hiện tại.")
    bot_result = db.execute(
        "INSERT INTO messages (conversation_id, role, text, type, data) VALUES (%s, %s, %s, %s, %s)",
        (conversation_id, "bot", saved_text, reply["type"], json.dumps(reply["data"], ensure_ascii=False) if reply["data"] is not None else None),
    )
    db.execute("UPDATE conversations SET updated_at = CURRENT_TIMESTAMP WHERE id = %s", (conversation_id,))
    return {"success": True,
            "userMessage": {"id": user_result.lastrowid, "role": "user", "text": text, "type": "TEXT", "data": None},
            "botMessage": {"id": bot_result.lastrowid, "role": "bot", **reply}}
