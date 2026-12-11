"""Existing keyword routing and single-turn Gemini responses."""

import logging
import re
from datetime import datetime, timezone

from fastapi import HTTPException

from server.services.ai_provider import AIUnavailable, ask_model
from server.services.portal_access import get_schedule_for_student, portal_session_required

logger = logging.getLogger(__name__)


def generate_study_text(prompt):
    reply = ask_model(prompt)
    if reply.calls or not reply.text:
        raise AIUnavailable("unavailable")
    return reply.text


def ai_failure_message(error, language):
    messages = {
        "disabled": ("Study AI has not been enabled for this deployment.", "Bản chạy này chưa bật AI hỗ trợ học tập."),
        "input_limit": ("This question is too long for the configured AI limit. Please shorten it.",
                        "Câu hỏi vượt giới hạn gửi AI. Bạn thử viết ngắn hơn nhé."),
        "rate_limit": ("Study AI has reached its request limit. Please try again later.",
                       "AI đã chạm giới hạn yêu cầu. Bạn thử lại sau nhé."),
        "unavailable": ("Study AI is temporarily unavailable.", "Trợ lý học tập hiện chưa khả dụng."),
    }
    return messages.get(str(error), messages["unavailable"])[0 if language == "en" else 1]


def is_schedule_query(message):
    return any(hint in message.lower() for hint in (
        "lich hoc", "lịch học", "thoi khoa bieu", "thời khóa biểu", "lich thi", "lịch thi",
        "class schedule", "study schedule", "my schedule", "timetable", "schedule this week",
        "what classes do i have",
    ))


def infer_schedule_scope(message):
    lower = message.lower()
    hints = ("hôm nay", "hom nay", "today", "ngày mai", "ngay mai", "tomorrow")
    explicit_date = re.search(r"\b\d{1,2}[/-]\d{1,2}([/-]\d{2,4})?\b|\b\d{4}-\d{2}-\d{2}\b", lower)
    return "day" if explicit_date or any(hint in lower for hint in hints) else "week"


def normalize_schedule_rows(payload):
    date = payload.get("date") or datetime.now(timezone.utc).date().isoformat()
    rows = payload.get("schedule") if isinstance(payload.get("schedule"), list) else []
    return [{
        "date": row.get("ngay_hoc") or row.get("ngayBatDauHoc") or date,
        "subject": row.get("ten_mon") or row.get("tenMonHoc") or row.get("tenHocPhan") or "Chua ro mon hoc",
        "room": row.get("phong_hoc") or row.get("tenPhong") or row.get("phongHoc") or "Chua co phong",
        "time": row.get("thoi_gian") or " - ".join(str(value) for value in (row.get("tuGio"), row.get("denGio")) if value) or "--:--",
    } for row in rows]


def text_response(text):
    return {"text": text, "type": "TEXT", "data": None}


def study_prompt(question, language):
    instruction = (
        "You are a study assistant for Ho Chi Minh City University of Transport (UTH). "
        "Answer general academic questions clearly and concisely. You have no access to private student records. "
        "For personal records, direct the student to the appropriate signed-in app feature or the university Portal. "
        "For UTH-specific requirements, say that you need a verified university source. Do not invent policies or official links. "
    )
    if language == "en":
        return f"{instruction}\nReply in English.\nStudent question: {question}"
    return f'{instruction}\nTrả lời bằng tiếng Việt, xưng hô "mình" và "bạn".\nCâu hỏi: {question}'


def general_study_reply(question, language):
    try:
        answer = generate_study_text(study_prompt(question, language))
    except AIUnavailable as error:
        return text_response(ai_failure_message(error, language))
    return text_response(answer[:16000])


def generate_guest_answer(text, language):
    if is_schedule_query(text):
        return ("Sign in and verify your Portal account to view your personal schedule." if language == "en"
                else "Bạn cần đăng nhập và xác thực Portal để xem lịch học cá nhân.")
    return general_study_reply(text, language)["text"]


def generate_bot_response(user_message, student, language="vi", *, portal_confirmed=False):
    language = "en" if language == "en" else "vi"
    lower = user_message.lower()
    name = student.get("display_name") or (f"Student {student['mssv']}" if language == "en" else f"Sinh viên {student['mssv']}")
    faculty = student.get("faculty") or ("not listed" if language == "en" else "chưa cập nhật ngành")
    own_profile_hints = ("mình là ai", "minh la ai", "tôi là ai", "toi la ai", "thông tin cá nhân",
                         "thong tin ca nhan", "ngành gì", "nganh gi")
    own_profile_hints_en = ("who am i", "my profile", "my student profile", "my student information", "what is my major")
    if any(hint in lower for hint in (own_profile_hints_en if language == "en" else own_profile_hints)):
        if language == "en":
            return text_response(f"You are {name} (student ID: {student['mssv']}), enrolled in {faculty}. I can only show information for the account you are signed in with.")
        return text_response(f"Bạn là {name} (MSSV: {student['mssv']}), ngành {faculty}. Mình chỉ hiển thị thông tin đúng với tài khoản bạn đang đăng nhập.")
    if is_schedule_query(user_message):
        try:
            if not portal_confirmed:
                raise portal_session_required()
            # Preserve current routing; natural-language date handling is outside this change.
            date = datetime.now(timezone.utc).date().isoformat()
            scope = infer_schedule_scope(user_message)
            payload = get_schedule_for_student(student["id"], date=date, scope=scope)
            rows = normalize_schedule_rows(payload)
            if not rows:
                if language == "en":
                    return text_response("UTH Portal shows no classes for this week." if scope == "week"
                                         else "UTH Portal shows no classes for the requested day.")
                return text_response("Hiện tại không tìm thấy lịch học nào trong tuần này theo dữ liệu Portal."
                                     if scope == "week" else "Hiện tại không tìm thấy lịch học nào cho ngày bạn yêu cầu.")
            text = (("Here is your schedule for this week." if scope == "week" else "Here is your schedule for the day.")
                    if language == "en" else
                    ("Đây là lịch học trong tuần của bạn." if scope == "week" else "Đây là lịch học theo ngày của bạn."))
            return {"text": text,
                    "type": "TABLE", "data": rows}
        except HTTPException as error:
            logger.warning("Portal schedule lookup failed (HTTP %s)", error.status_code)
            if error.status_code == 403:
                message = ("Verify your UTH Portal account from the account menu before checking your schedule."
                           if language == "en" else "Bạn cần xác thực tài khoản Portal từ menu tài khoản trước khi xem lịch học.")
            elif error.status_code == 502:
                message = ("UTH Portal responded, but the schedule data is missing or invalid. Please try again later."
                           if language == "en" else "Portal đã phản hồi nhưng dữ liệu lịch học đang thiếu hoặc không đúng định dạng. Bạn thử lại sau nhé.")
            else:
                message = ("The schedule is unavailable because UTH Portal or the network is having a problem. Please try again later."
                           if language == "en" else "Không thể lấy lịch học lúc này do Portal hoặc kết nối đang gặp sự cố. Bạn thử lại sau nhé.")
            return text_response(message)
        except Exception as error:
            logger.warning("Portal schedule lookup failed (%s)", type(error).__name__)
            return text_response("The schedule is unavailable because UTH Portal or the network is having a problem. Please try again later."
                                 if language == "en" else "Không thể lấy lịch học lúc này do Portal hoặc kết nối đang gặp sự cố. Bạn thử lại sau nhé.")
    return general_study_reply(user_message, language)
