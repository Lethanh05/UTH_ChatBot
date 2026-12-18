"""Recognize common private data before a chat turn is stored or sent to AI."""

import re
import unicodedata

from fastapi import HTTPException


PRIVATE_FORMATS = re.compile(
    r"(?<![\w.+-])[\w.+-]+@[\w-]+(?:\.[\w-]+)+"
    r"|(?<!\w)\d{8,}(?!\w)"
    r"|(?<!\w)(?:\+?84|0)[ .-]?(?:\d[ .-]?){8}\d(?!\w)"
    r"|\b(?:\d{4}[ -]){3}\d{4}\b"
    r"|\beyj[a-z0-9_-]+\.[a-z0-9_-]+\.[a-z0-9_-]+\b"
    r"|\b(?:aiza[a-z0-9_-]{25,}|(?:sk|ghp|github_pat)[_-][a-z0-9_-]{16,})\b"
    r"|-----begin [a-z ]*private key-----"
)

CREDENTIAL_VALUE = re.compile(
    r"\b(?:(?:mat khau|password)(?:[ _-]portal)?|passcode|otp|ma (?:xac thuc|khoi phuc|otp)|pin"
    r"|token|(?:access|refresh|session|auth)[_ -]token|(?:gemini[_ -])?api[_ -]?key|authorization|cookie|uth_session)\b"
    r"[ \t]*(?:[:=]|\bcua (?:toi|minh|em) la\b|\bla\b|\bis\b)\s*"
    r"(?!gi\b|what\b|how\b)\S"
)

PERSONAL_VALUE = re.compile(
    r"\b(?:mssv|ma sinh vien|student[ _-]?(?:id|number))\b\s*(?::|=|la\b|is\b)?\s*"
    r"(?=[a-z0-9-]*\d)[a-z0-9-]+\b"
    r"|\b(?:ho (?:va )?ten|full name|ten (?:toi|minh|em)|my name|dia chi nha|home address"
    r"|ngay sinh|date of birth|dob)\b\s*(?:[:=]|la\b|is\b)\s*(?!gi\b|what\b)\S"
    r"|\b(?:gpa|diem(?: so)?|grade)\b[^\n:=?!]{0,35}"
    r"\b(?:cua (?:toi|minh|em)|my|la|is)\s*(?:la\s+|is\s+)?[:=]?\s*\d+(?:[.,]\d+)?\b"
    r"|\bmy (?:gpa|grade)\s*(?::|=|is\b)?\s*\d+(?:[.,]\d+)?\b"
    r"|\b(?:bang diem|transcript)\s*[:=]\s*\S"
)

PERSONAL_LOOKUP = re.compile(
    r"\b(?:lich hoc|lich thi|thoi khoa bieu|thong tin ca nhan|ho so|bang diem|diem so|hoc phi|gpa"
    r"|tien do hoc tap|tin chi tich luy|hoc phan da dang ky|len truong|mon nao|tiet nao|(?:class|exam) schedule"
    r"|timetable|profile|student information|transcript|grades|tuition|academic progress|registered courses)\b"
)
OTHER_ACCOUNT = re.compile(
    r"\b(?:nguoi khac|sinh vien khac|tai khoan khac|ban (?:cua )?(?:toi|minh|em)|another (?:student|person|account)"
    r"|someone else(?:'s)?|my (?:friend|classmate)(?:'s)?)\b"
)
NAMED_LOOKUP = re.compile(
    r"\b(?:lich hoc|lich thi|thoi khoa bieu|thong tin ca nhan|ho so|bang diem)\s+(?:cua|cho)\s+"
    r"(?!(?:toi|minh|em|ban than|tuan|ngay|thang|hoc ky|truong|lop|khoa|chuong trinh)\b)\w"
    r"|\b(?:class schedule|exam schedule|timetable|(?:student )?profile|transcript)\s+(?:for|of)\s+"
    r"(?!(?:me|my own|today|tomorrow|(?:next|this|last)\s+(?:week|month|term|semester)"
    r"|the\s+(?:week|month|term|semester|university|course|class))\b)\w"
)


def _normalized(text):
    text = unicodedata.normalize("NFKD", text).casefold().replace("đ", "d")
    return "".join(character for character in text if unicodedata.category(character) not in {"Mn", "Cf"})


def normalized_chat_text(text):
    return " ".join(_normalized(text).split())


def _contains_identifier(text, identifiers):
    for value in identifiers:
        identifier = " ".join(_normalized(value or "").split())
        if len(identifier) >= 4 and re.search(rf"(?<!\w){re.escape(identifier)}(?!\w)", text):
            return True
    return False


def check_chat_input(text, language, *, identifiers=()):
    normalized = normalized_chat_text(text)
    if (PRIVATE_FORMATS.search(normalized) or CREDENTIAL_VALUE.search(normalized)
            or PERSONAL_VALUE.search(normalized) or _contains_identifier(normalized, identifiers)):
        message = ("Remove credentials or personal details and try sending your question again." if language == "en"
                   else "Hãy bỏ thông tin cá nhân hoặc thông tin đăng nhập rồi gửi lại câu hỏi.")
        raise HTTPException(422, {"success": False, "code": "private_message_input", "message": message})

    if NAMED_LOOKUP.search(normalized) or (PERSONAL_LOOKUP.search(normalized) and OTHER_ACCOUNT.search(normalized)):
        message = ("The app can only look up personal data for the signed-in account." if language == "en"
                   else "Ứng dụng chỉ tra cứu dữ liệu cá nhân của tài khoản đang đăng nhập.")
        raise HTTPException(403, {"success": False, "code": "personal_account_scope", "message": message})
