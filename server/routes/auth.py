from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from server.database import db
from server.security import create_token, decrypt, encrypt, legacy_password_matches

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


class LoginBody(BaseModel):
    mssv: str = ""
    password: str = ""


@router.post("/login")
def login(body: LoginBody):
    if not body.mssv or not body.password:
        raise HTTPException(400, {"success": False, "message": "Vui lòng nhập đầy đủ MSSV và Mật khẩu."})
    student = db.one("SELECT * FROM students WHERE mssv = %s", (body.mssv,))
    if student is None:
        display_name = f"Sinh viên {body.mssv}"
        result = db.execute(
            "INSERT INTO students (mssv, password, display_name, portal_verified) VALUES (%s, %s, %s, %s)",
            (body.mssv, encrypt(body.password), display_name, 0),
        )
        student_id, verified = result.lastrowid, 0
    else:
        student_id = student["id"]
        display_name = student["display_name"]
        verified = int(student.get("portal_verified") or 0)
        try:
            matched = body.password == decrypt(student["password"])
        except (ValueError, TypeError, UnicodeError):
            matched = legacy_password_matches(body.password, student["password"])
            if matched:
                db.execute("UPDATE students SET password = %s WHERE id = %s", (encrypt(body.password), student_id))
        if not matched:
            raise HTTPException(401, {"success": False, "message": "Sai mật khẩu đăng nhập Chatbot."})
    return {
        "success": True, "message": "Đăng nhập thành công!",
        "token": create_token(student_id, body.mssv, display_name),
        "student": {"id": student_id, "mssv": body.mssv, "display_name": display_name,
                    "portal_verified": verified},
    }
