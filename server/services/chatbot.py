"""Existing keyword routing and single-turn Gemini responses."""

import logging
import re
import time
from datetime import datetime, timezone

import httpx
from fastapi import HTTPException

from server.config import settings
from server.services import portal_client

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


def generate_bot_response(user_message, student):
    lower = user_message.lower()
    name = student.get("display_name") or f"Sinh vien {student['mssv']}"
    faculty = student.get("faculty") or "chua cap nhat nganh"
    if any(hint in lower for hint in ("mình là ai", "minh la ai", "tôi là ai", "toi la ai",
                                     "thông tin cá nhân", "thong tin ca nhan", "ngành gì", "nganh gi")):
        return text_response(f"Bạn là {name} (MSSV: {student['mssv']}), ngành {faculty}. Mình chỉ hiển thị thông tin đúng với tài khoản bạn đang đăng nhập.")
    if is_schedule_query(user_message):
        if not int(student.get("portal_verified") or 0):
            return text_response("Bạn cần xác thực tài khoản sinh viên trong menu 3 chấm trước khi xem lịch học.")
        if not student.get("decryptedPassword"):
            return text_response("Không thể đọc thông tin đăng nhập Portal. Bạn hãy đăng xuất và đăng nhập lại.")
        try:
            # Preserve current routing; natural-language date handling is outside this change.
            date = datetime.now(timezone.utc).date().isoformat()
            scope = infer_schedule_scope(user_message)
            payload = portal_client.get_schedule(
                portal_client.LoginRequest(username=student["mssv"], password=student["decryptedPassword"]),
                date=date, scope=scope,
            )
            rows = normalize_schedule_rows(payload)
            if not rows:
                return text_response("Hiện tại không tìm thấy lịch học nào trong tuần này theo dữ liệu Portal."
                                     if scope == "week" else "Hiện tại không tìm thấy lịch học nào cho ngày bạn yêu cầu.")
            return {"text": "Đây là lịch học trong tuần của bạn. " if scope == "week" else "Đây là lịch học theo ngày của bạn  ",
                    "type": "TABLE", "data": rows}
        except HTTPException as error:
            logger.warning("Portal schedule lookup failed (HTTP %s)", error.status_code)
            if error.status_code in (401, 403):
                message = "Không thể xác thực với Portal. Bạn hãy đăng nhập lại và xác thực tài khoản Portal trước khi xem lịch học."
            elif error.status_code == 502:
                message = "Portal đã phản hồi nhưng dữ liệu lịch học đang thiếu hoặc không đúng định dạng. Bạn thử lại sau nhé."
            else:
                message = "Không thể lấy lịch học lúc này do Portal hoặc kết nối đang gặp sự cố. Bạn thử lại sau nhé."
            return text_response(message)
        except Exception as error:
            logger.warning("Portal schedule lookup failed (%s)", type(error).__name__)
            return text_response("Không thể lấy lịch học lúc này do Portal hoặc kết nối đang gặp sự cố. Bạn thử lại sau nhé.")
    try:
        prompt = (
            "Bạn là trợ lý ảo hỗ trợ sinh viên Trường Đại học Giao thông Vận tải Thành phố Hồ Chí Minh (UTH). \n"
            f"    Người đang hỏi bạn là sinh viên tên {name} (MSSV: {student['mssv']}, ngành: {faculty}). \n"
            "    Bạn chỉ được phép trả thông tin cá nhân của chính sinh viên đang đăng nhập này. Nếu người dùng hỏi thông tin của sinh viên khác, hãy từ chối lịch sự và yêu cầu họ đăng nhập tài khoản tương ứng.\n"
            '    Hãy trả lời thân thiện, ngắn gọn, đúng trọng tâm và xưng hô "mình" và "bạn". Chỉ chào hỏi lần đầu tiên và không cần nhắc lại tên/MSSV ở các câu trả lời sau. \n'
            f"    Câu hỏi của sinh viên: {user_message}"
        )
        return text_response(generate_with_gemini_fallback(prompt))
    except Exception as error:
        logger.warning("Gemini request failed (%s)", type(error).__name__)
        if "MISSING_GEMINI_API_KEY" in str(error):
            return text_response("Hệ thống AI chưa được cấu hình GEMINI_API_KEY.")
        return text_response(f"Mình đang tạm lỗi AI, nhưng vẫn xác nhận bạn là {name} ({student['mssv']}).")
