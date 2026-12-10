"""Existing keyword routing and single-turn Gemini responses."""

import logging
import re
import time
from datetime import datetime, timezone

import httpx
from fastapi import HTTPException

from server.config import settings
from server.services.portal_access import get_schedule_for_student, portal_session_required

logger = logging.getLogger(__name__)
GEMINI_MODELS = ("gemini-2.5-flash", "gemini-2.5-flash-lite", "gemini-3-flash", "gemini-3.1-flash-lite")


def generate_with_gemini_fallback(prompt):
    if not settings.gemini_api_key:
        raise RuntimeError("MISSING_GEMINI_API_KEY")
    last_error = None
    with httpx.Client(timeout=120) as client:
        for model in GEMINI_MODELS:
            try:
                response = client.post(
                    f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                    headers={"x-goog-api-key": settings.gemini_api_key},
                    json={"contents": [{"role": "user", "parts": [{"text": prompt}]}]},
                )
                response.raise_for_status()
                candidates = response.json().get("candidates") or []
                if not candidates:
                    raise RuntimeError("Gemini returned no response candidate")
                parts = candidates[0].get("content", {}).get("parts", [])
                return "".join(part.get("text", "") for part in parts if not part.get("thought"))
            except (httpx.HTTPError, ValueError, RuntimeError) as error:
                last_error = error
                if isinstance(error, httpx.HTTPStatusError) and error.response.status_code in (429, 503):
                    time.sleep(1.2)
    raise last_error or RuntimeError("Khong the goi Gemini")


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


def generate_guest_answer(text, language):
    if is_schedule_query(text):
        return ("Sign in and verify your Portal account to view your personal schedule." if language == "en"
                else "Bạn cần đăng nhập và xác thực Portal để xem lịch học cá nhân.")
    instruction = (
        "You are a study assistant for a guest with no student identity or access to private student data. "
        "Answer general study questions clearly. If asked for personal student data, explain it requires signing in. "
        + ("Reply in English." if language == "en" else "Reply in Vietnamese.")
    )
    try:
        return generate_with_gemini_fallback(f"{instruction}\nQuestion: {text}")
    except Exception:
        return ("The study assistant is temporarily unavailable." if language == "en"
                else "Trợ lý học tập hiện chưa khả dụng.")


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
    try:
        prompt = (
            ("You are the virtual assistant for students at Ho Chi Minh City University of Transport (UTH).\n"
             f"The student asking is {name} (student ID: {student['mssv']}, program: {faculty}).\n"
             "Only provide personal information about the signed-in student. If asked for another student's information, politely refuse and ask them to sign in to the appropriate account.\n"
             "Reply in English, warmly and concisely. Address the student as you. Greet them only in the first interaction and do not repeat their name or student ID in later answers.\n"
             f"Student question: {user_message}") if language == "en" else
            ("Bạn là trợ lý ảo hỗ trợ sinh viên Trường Đại học Giao thông Vận tải Thành phố Hồ Chí Minh (UTH). \n"
            f"    Người đang hỏi bạn là sinh viên tên {name} (MSSV: {student['mssv']}, ngành: {faculty}). \n"
            "    Bạn chỉ được phép trả thông tin cá nhân của chính sinh viên đang đăng nhập này. Nếu người dùng hỏi thông tin của sinh viên khác, hãy từ chối lịch sự và yêu cầu họ đăng nhập tài khoản tương ứng.\n"
            '    Hãy trả lời thân thiện, ngắn gọn, đúng trọng tâm và xưng hô "mình" và "bạn". Chỉ chào hỏi lần đầu tiên và không cần nhắc lại tên/MSSV ở các câu trả lời sau. \n'
            f"    Câu hỏi của sinh viên: {user_message}")
        )
        return text_response(generate_with_gemini_fallback(prompt))
    except Exception as error:
        logger.warning("Gemini request failed (%s)", type(error).__name__)
        if "MISSING_GEMINI_API_KEY" in str(error):
            return text_response("The AI service is not configured with GEMINI_API_KEY." if language == "en"
                                 else "Hệ thống AI chưa được cấu hình GEMINI_API_KEY.")
        return text_response(f"The AI assistant is temporarily unavailable. You are signed in as {name} ({student['mssv']})."
                             if language == "en" else f"Mình đang tạm lỗi AI, nhưng vẫn xác nhận bạn là {name} ({student['mssv']}).")
