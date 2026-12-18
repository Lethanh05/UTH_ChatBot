"""Route requests for student records to their official source."""

import re

from server.services.chat_privacy import normalized_chat_text

PORTAL_LINK = "[Portal UTH](https://portal.ut.edu.vn/)"

RECORD_TOPICS = (
    (r"\b(?:bang diem|ket qua hoc tap|diem (?:mon|hoc phan|hoc ky|tich luy)|"
     r"gpa|transcript|academic results|grades)\b|^(?:xem|tra cuu|kiem tra) diem$",
     "điểm và GPA", "grades and GPA"),
    (r"\b(?:hoc phi|cong no|tuition|fee balance)\b",
     "học phí", "tuition"),
    (r"\b(?:hoc phan da dang ky|mon (?:hoc )?da dang ky|mon nao da dang ky|"
     r"(?:registered|enrolled) courses|courses (?:i|we) (?:already )?(?:registered for|enrolled in))\b",
     "học phần đã đăng ký", "registered courses"),
    (r"\b(?:tien do hoc tap|tien do tich luy|tin chi (?:da )?tich luy|con thieu mon nao|"
     r"academic progress|completed credits|earned credits|remaining courses)\b",
     "tiến độ học tập", "academic progress"),
)
LOOKUP = re.compile(
    r"^(?:(?:cho|giup) (?:minh|toi|em) )?(?:xem|tra cuu|kiem tra|thanh toan|dong|show|view|check|pay)\b"
)
OWN_RECORD = re.compile(r"\b(?:cua (?:minh|toi|em)|minh|toi|em|my|i)\b")
RECORD_DETAILS = re.compile(
    r"\b(?:hoc ky (?:nay|truoc|\d+)|(?:con|can|phai) (?:dong|nop)|con bao nhieu|"
    r"(?:this|last) (?:term|semester)|outstanding balance)\b"
)
GENERAL_QUESTION = re.compile(
    r"^(?:cach tinh|cong thuc|giai thich|dinh nghia|how (?:to|do you) calculate|explain|what does)\b"
    r"|\b(?:la gi|duoc cong bo o dau|cua truong|chinh sach|quy dinh|policy|published)\b"
)
GPA_FORECAST = re.compile(
    r"\b(?:gpa du kien|du tinh gpa|du doan gpa|tinh gpa (?:du kien|gia dinh)|"
    r"project(?:ed)? gpa|estimate (?:my )?gpa)\b"
)


def wants_refresh(question):
    return bool(re.search(r"\b(?:cap nhat|lam moi|moi nhat|kiem tra lai|refresh|latest|update)\b",
                          normalized_chat_text(question)))


def summary_topic(question):
    text = normalized_chat_text(question).strip(" .!?")
    match = re.fullmatch(
        r"(?:(?:cho|giup) (?:minh|toi|em) )?"
        r"(?:(?:xem|kiem tra|tra cuu|cap nhat|lam moi|show|refresh|what is) (?:lai )?)?"
        r"(?:my )?(gpa(?: tong hop)?|tien do hoc tap(?: tong hop)?|academic progress|tong quan hoc tap|academic summary)"
        r"(?: (?:hien tai|moi nhat|cua (?:toi|minh|em)|la bao nhieu|bao nhieu|the nao|giup toi))*", text)
    if not match:
        return None
    topic = match.group(1).removesuffix(" tong hop")
    return {"gpa": "gpa", "tien do hoc tap": "progress", "academic progress": "progress"}.get(topic, "summary")


def academic_record_reply(question, language):
    text = normalized_chat_text(question).strip(" .!?")
    if summary_topic(question):
        return (f"Check your grades and GPA or progress on {PORTAL_LINK}." if language == "en"
                else f"Bạn có thể xem điểm và GPA hoặc tiến độ học tập trên {PORTAL_LINK}.")
    if GPA_FORECAST.search(text):
        if language == "en":
            return f"A personal GPA forecast requires your current records and verified academic rules. Check your official GPA on {PORTAL_LINK}."
        return f"Để tính GPA dự kiến, cần điểm hiện tại và quy tắc đào tạo đã xác minh. Bạn có thể xem GPA chính thức trên {PORTAL_LINK}."
    if GENERAL_QUESTION.search(text):
        return None

    for pattern, vietnamese, english in RECORD_TOPICS:
        match = re.search(pattern, text)
        if match and (match.group() == text or LOOKUP.search(text)
                      or OWN_RECORD.search(text) or RECORD_DETAILS.search(text)):
            if language == "en":
                return f"For your {english}, sign in to {PORTAL_LINK} and open the relevant section."
            return f"Để xem {vietnamese} của bạn, hãy đăng nhập {PORTAL_LINK} và mở mục tương ứng."
    return None
