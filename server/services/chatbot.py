"""Compose local schedule, public-knowledge, and general study replies."""

import logging
from datetime import datetime

from fastapi import HTTPException
from server.services import portal_maintenance

from server.services.academic_records import PORTAL_LINK, academic_record_reply
from server.services.ai_provider import AIUnavailable, ask_model
from server.services.knowledge import knowledge_answer
from server.services.portal_access import get_academic_summary, get_schedule_for_student, portal_session_required
from server.services.schedule_dates import VIETNAM_TIME
from server.services.schedule_intent import schedule_query
from server.services.schedule_tools import may_need_schedule_tool
from server.services.study import MODE_INSTRUCTIONS, is_study_follow_up, study_mode_for, summary_needs_text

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


def normalize_schedule_rows(payload):
    return [{
        "date": row.get("ngay_hoc") or row.get("ngayBatDauHoc"),
        "subject": row.get("ten_mon") or row.get("tenMonHoc") or row.get("tenHocPhan"),
        "room": row.get("phong_hoc") or row.get("tenPhong") or row.get("phongHoc"),
        "time": row.get("thoi_gian") or " - ".join(str(value) for value in (row.get("tuGio"), row.get("denGio")) if value) or None,
        "status": row.get("trang_thai") or row.get("status"),
    } for row in payload["schedule"]]


def text_response(text):
    return {"text": text, "type": "TEXT", "data": None}


def is_profile_query(message):
    lower = message.lower().strip(" .?!")
    return lower in {"thông tin cá nhân", "thong tin ca nhan", "profile"} or any(hint in lower for hint in (
        "mình là ai", "minh la ai", "tôi là ai", "toi la ai", "thông tin cá nhân của mình", "thông tin cá nhân của tôi",
        "hồ sơ của mình", "hồ sơ của tôi", "mình học ngành gì", "tôi học ngành gì", "mssv của mình", "mssv của tôi",
        "who am i", "my profile", "my student profile", "my student information", "what is my major", "my student id",
    ))


def study_prompt(question, language, *, mode="explain", context=None):
    instruction = (
        "You are a study assistant for Ho Chi Minh City University of Transport (UTH). "
        "Answer general academic questions clearly and concisely. You have no access to private student records. "
        "For personal records, direct the student to the appropriate signed-in app feature or the university Portal. "
        "For UTH-specific requirements, say that you need a verified university source. Do not invent policies or official links. "
    )
    instruction += MODE_INSTRUCTIONS[mode]
    if context:
        instruction += "\n" + context.prompt_block()
    if language == "en":
        return f"{instruction}\nReply in English.\nStudent question: {question}"
    return f'{instruction}\nTrả lời bằng tiếng Việt, xưng hô "mình" và "bạn".\nCâu hỏi: {question}'


def study_reply(question, language, *, requested_mode="auto", context=None, user_message_id=None):
    english = language == "en"
    mode = study_mode_for(question, requested_mode, context)
    if mode == "summary" and summary_needs_text(question):
        return text_response("Paste the text you want me to summarize." if english
                             else "Bạn dán văn bản cần tóm tắt vào tin nhắn nhé.")
    if is_study_follow_up(question) and context is None:
        return text_response("Please paste the exercise or step you want to continue with." if english
                             else "Bạn gửi lại đề bài hoặc bước bạn muốn mình giải thích tiếp nhé.")
    try:
        answer = generate_study_text(study_prompt(question, language, mode=mode, context=context))
    except AIUnavailable as error:
        return text_response(ai_failure_message(error, language))
    if mode == "practice":
        label = "AI-generated practice. This is not an official examination."
        if not english:
            label = "Bài luyện tập do AI tạo, không phải đề thi chính thức của UTH."
        answer = f"{label}\n\n{answer}"
    result = text_response(answer[:16000])
    if user_message_id is not None:
        result["data"] = {"study": {"mode": mode, "userMessageId": user_message_id}}
    return result


def generate_guest_answer(text, language, *, study_mode="auto"):
    academic_reply = academic_record_reply(text, language)
    if academic_reply is not None:
        if portal_maintenance.active():
            return portal_maintenance.notice(language)
        return academic_reply
    query = schedule_query(text)
    if portal_maintenance.active() and (query or may_need_schedule_tool(text) or is_profile_query(text)):
        return portal_maintenance.notice(language)
    if query and query.kind == "exam":
        return unsupported_exam_schedule(language)
    if query or may_need_schedule_tool(text):
        return ("Sign in and verify your Portal account to view your personal schedule." if language == "en"
                else "Bạn cần đăng nhập và xác thực Portal để xem lịch học cá nhân.")
    if is_profile_query(text):
        return ("Sign in to view information for your account." if language == "en"
                else "Bạn cần đăng nhập để xem thông tin tài khoản của mình.")
    public = knowledge_answer(text, language)
    if public is not None:
        answer, citations = public
        if citations:
            links = "\n".join(f'- [{item["title"]} · {item["locator"]}](<{item["url"]}>)' for item in citations)
            answer += f"\n\n{'Sources' if language == 'en' else 'Nguồn'}\n{links}"
        return answer
    return study_reply(text, language, requested_mode=study_mode)["text"]


def unsupported_exam_schedule(language):
    return (f"Exam schedules are not available in the app yet. Check {PORTAL_LINK} for exam information."
            if language == "en" else f"Ứng dụng chưa hỗ trợ lịch thi. Bạn có thể xem thông tin lịch thi trên {PORTAL_LINK}.")


def source_note(payload, english):
    fetched = datetime.fromisoformat(payload["fetchedAt"]).astimezone(VIETNAM_TIME).strftime("%d/%m/%Y %H:%M")
    label = "Fetched from UTH Portal" if english else "Lấy từ Portal UTH"
    if payload.get("cacheState") in ("stale", "fallback"):
        label = ("Saved data, possibly outdated. Last fetched" if english
                 else "Dữ liệu đã lưu có thể đã thay đổi. Lần cập nhật cuối")
    return f"\n\n{label} · {fetched} (UTC+7)"


def summary_reply(student, topic, language, refresh):
    english = language == "en"
    fallback = student["login_method"] == "fallback"
    if not student["portal_confirmed"] and not fallback:
        return "Verify your Portal account." if english else "Bạn cần xác thực Portal."
    try:
        result = get_academic_summary(student["id"], student["mssv"], fallback=fallback,
                                      refresh=refresh, progress_only=topic == "progress")
    except HTTPException as error:
        if portal_maintenance.active():
            return portal_maintenance.notice(language)
        if fallback:
            return "No saved summary yet." if english else "Chưa có tổng quan học tập đã lưu."
        code = error.detail.get("code") if isinstance(error.detail, dict) else None
        if code == "portal_source_unavailable":
            return ("Academic summary requires a verified UTH Android session." if english else
                    "Để xem GPA và tiến độ, bạn cần xác thực Portal qua kết nối UTH Android.")
        if code == "portal_identity_mismatch":
            return ("Portal account mismatch. Verify again." if english else
                    "Hồ sơ Portal chưa khớp với tài khoản đang đăng nhập. Bạn cần xác thực lại.")
        if error.status_code == 502:
            return ("UTH returned incomplete academic data." if english else
                    "UTH trả về dữ liệu hồ sơ hoặc tổng quan học tập thiếu hay sai định dạng.")
        if code == "portal_read_denied":
            profile = error.detail.get("stage") == "profile"
            stage = ("profile" if profile else "academic summary") if english else (
                "hồ sơ sinh viên" if profile else "tổng quan học tập")
            lines = [f"UTH denied access to your {stage}." if english else
                     f"UTH từ chối yêu cầu đọc {stage} qua ứng dụng."]
            if topic != "progress":
                label = "View cumulative GPA" if english else "Xem điểm trung bình tích lũy (hệ 4 và hệ 10)"
                lines.append(f"[{label}](https://portal.ut.edu.vn/transcript)")
            if topic != "gpa":
                label = "View study progress" if english else "Xem tiến độ học tập"
                lines.append(f"[{label}](https://portal.ut.edu.vn/dashboard)")
            return "\n\n".join(lines)
        if error.status_code == 403:
            return "Verify your Portal account." if english else "Bạn cần xác thực lại Portal."
        return (f"Summary unavailable. Check {PORTAL_LINK}." if english
                else f"Chưa lấy được tổng quan học tập. Bạn có thể kiểm tra trên {PORTAL_LINK}.")
    lines = []
    if topic != "progress":
        lines.append(f"**GPA** · {result['gpa'] if result['gpa'] is not None else '—'}")
    if topic != "gpa":
        progress = result["studyProgress"]
        values = [str(progress[k]) if progress[k] is not None else "—" for k in ("current", "total")]
        label = "Academic progress" if english else "Tiến độ học tập"
        lines.append(f"**{label}** · {' / '.join(values)}")
    return "\n\n".join(lines) + source_note(result, english)


def generate_schedule_response(query, language, *, student_id, portal_confirmed, fallback=False, refresh=False):
    english = language == "en"
    if query.kind == "exam":
        return text_response(unsupported_exam_schedule(language))
    if query.kind == "clarify":
        return text_response("Which week or exact date should I check? You can enter a full date, such as 25/12/2026."
                             if english else "Bạn muốn xem tuần nào hoặc ngày nào? Bạn có thể nhập ngày đầy đủ, ví dụ 25/12/2026.")
    if query.kind == "invalid":
        return text_response("That date is not valid. Please enter a full date, such as 25/12/2026."
                             if english else "Ngày đó không hợp lệ. Bạn nhập lại ngày đầy đủ, ví dụ 25/12/2026 nhé.")

    period = query.period
    start, end = period.start.strftime("%d/%m/%Y"), period.end.strftime("%d/%m/%Y")
    dates = start if period.scope == "day" else f"{start} {'to' if english else 'đến'} {end}"
    try:
        if not portal_confirmed and not fallback:
            raise portal_session_required()
        payload = get_schedule_for_student(student_id, date=period.start.isoformat(), scope=period.scope,
                                           fallback=fallback, refresh=refresh)
        rows = normalize_schedule_rows(payload)
        if rows:
            text = f"Your class schedule ({dates})." if english else f"Lịch học của bạn ({dates})."
        else:
            text = (f"UTH Portal shows no classes for {dates}." if english
                    else f"Portal UTH không có buổi học nào trong khoảng đã tra ({dates}).")
        text += source_note(payload, english)
        return {"text": text, "type": "TABLE", "data": rows} if rows else text_response(text)
    except HTTPException as error:
        logger.warning("Portal schedule lookup failed (HTTP %s)", error.status_code)
        if portal_maintenance.active():
            return text_response(portal_maintenance.notice(language))
        if fallback and error.status_code == 403:
            message = "No saved schedule for these dates." if english else "Chưa có lịch đã lưu cho khoảng này."
        elif error.status_code == 403:
            message = ("Verify your UTH Portal account before checking the schedule." if english
                       else "Bạn cần xác thực tài khoản Portal trước khi xem lịch học.")
        elif error.status_code == 502:
            message = ("UTH Portal returned missing or invalid schedule data." if english
                       else "Portal đã phản hồi nhưng dữ liệu lịch học đang thiếu hoặc sai định dạng.")
        elif error.status_code == 409:
            message = ("The current Portal session cannot access the class schedule." if english
                       else "Phiên Portal hiện tại không hỗ trợ tra cứu lịch học.")
        else:
            message = ("The schedule is unavailable because UTH Portal or the network is having a problem." if english
                       else "Không thể lấy lịch học lúc này do Portal hoặc kết nối đang gặp sự cố.")
        return text_response(f"{message} ({dates})")


def generate_bot_response(user_message, language="vi", *, mssv, display_name, faculty,
                          study_mode="auto", study_context=None, user_message_id=None):
    if is_profile_query(user_message):
        name = display_name or (f"Student {mssv}" if language == "en" else f"Sinh viên {mssv}")
        program = faculty or ("not listed" if language == "en" else "chưa cập nhật ngành")
        if language == "en":
            return text_response(f"You are {name} (student ID: {mssv}), enrolled in {program}. I can only show information for the account you are signed in with.")
        return text_response(f"Bạn là {name} (MSSV: {mssv}), ngành {program}. Mình chỉ hiển thị thông tin đúng với tài khoản bạn đang đăng nhập.")
    public = knowledge_answer(user_message, language)
    if public is not None:
        answer, citations = public
        return {"text": answer, "type": "TEXT", "data": {"sources": citations} if citations else None}
    return study_reply(user_message, language, requested_mode=study_mode, context=study_context,
                       user_message_id=user_message_id)
