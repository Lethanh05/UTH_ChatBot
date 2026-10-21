"""JWT and AES compatibility with the existing account database."""

import os
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from cryptography.hazmat.primitives import padding
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from fastapi import HTTPException, Request

from server.config import settings


def encrypt(text: str) -> str:
    iv = os.urandom(16)
    padder = padding.PKCS7(128).padder()
    padded = padder.update(text.encode("utf-8")) + padder.finalize()
    encryptor = Cipher(algorithms.AES(settings.encryption_key.encode("utf-8")), modes.CBC(iv)).encryptor()
    encrypted = encryptor.update(padded) + encryptor.finalize()
    return f"{iv.hex()}:{encrypted.hex()}"


def decrypt(text: str) -> str:
    iv_hex, encrypted_hex = text.split(":", 1)
    decryptor = Cipher(
        algorithms.AES(settings.encryption_key.encode("utf-8")), modes.CBC(bytes.fromhex(iv_hex))
    ).decryptor()
    padded = decryptor.update(bytes.fromhex(encrypted_hex)) + decryptor.finalize()
    unpadder = padding.PKCS7(128).unpadder()
    return (unpadder.update(padded) + unpadder.finalize()).decode("utf-8")


def legacy_password_matches(password: str, stored: str) -> bool:
    try:
        # bcryptjs uses the first 72 UTF-8 bytes, including for old seed records.
        return bcrypt.checkpw(password.encode("utf-8")[:72], stored.encode("utf-8"))
    except (ValueError, TypeError):
        return False


def create_token(student_id: int, mssv: str, display_name: str) -> str:
    now = datetime.now(timezone.utc)
    return jwt.encode(
        {"id": student_id, "mssv": mssv, "display_name": display_name,
         "iat": now, "exp": now + timedelta(hours=24)},
        settings.jwt_secret, algorithm="HS256",
    )


def _decode(token: str) -> dict:
    return jwt.decode(token, settings.jwt_secret, algorithms=["HS256"])


def authenticate(request: Request) -> dict:
    header = request.headers.get("authorization", "")
    pieces = header.split(" ")
    token = pieces[1] if len(pieces) > 1 else ""
    if not token:
        raise HTTPException(401, {"success": False, "message": "Không tìm thấy token. Vui lòng đăng nhập."})
    try:
        return _decode(token)
    except jwt.InvalidTokenError:
        raise HTTPException(403, {"success": False, "message": "Token không hợp lệ hoặc đã hết hạn."}) from None


def authenticate_portal(request: Request) -> dict:
    header = request.headers.get("authorization", "")
    token = header.split(" ", 1)[1] if header.startswith("Bearer ") else header
    if not token:
        raise HTTPException(401, {"message": "Thiếu token đăng nhập"})
    try:
        return _decode(token)
    except jwt.InvalidTokenError:
        raise HTTPException(403, {"message": "Token không hợp lệ"}) from None
