"""App credentials and compatibility with legacy password records."""

import hashlib
import hmac
import os
from threading import BoundedSemaphore

import bcrypt
from cryptography.hazmat.primitives import padding
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from fastapi import HTTPException, Request

from server.config import settings
from server.database import db
from server.services.app_sessions import read_session


_password_workers = BoundedSemaphore(4)


def _password_digest(password: str, salt: bytes) -> bytes:
    with _password_workers:
        return hashlib.scrypt(password.encode("utf-8"), salt=salt, n=2**15, r=8, p=3, maxmem=64 * 1024**2, dklen=32)


def hash_app_password(password: str) -> str:
    salt = os.urandom(16)
    return "$".join(("scrypt-v1", salt.hex(), _password_digest(password, salt).hex()))


def app_password_matches(password: str, stored: str) -> bool:
    if stored.startswith(("$2a$", "$2b$", "$2y$")):
        return legacy_password_matches(password, stored)
    try:
        scheme, salt_hex, digest_hex = stored.split("$")
        salt, digest = bytes.fromhex(salt_hex), bytes.fromhex(digest_hex)
        if scheme != "scrypt-v1" or len(salt) != 16 or len(digest) != 32:
            return False
        return hmac.compare_digest(_password_digest(password, salt), digest)
    except (ValueError, UnicodeError):
        return False


def upgrade_legacy_password(password: str, stored: str | None) -> str | None:
    if not stored:
        return None
    if stored.startswith(("$2a$", "$2b$", "$2y$")):
        # Preserve bcrypt's original 72-byte semantics until the password is changed.
        return stored if legacy_password_matches(password, stored) else None
    try:
        matches = hmac.compare_digest(password.encode("utf-8"), decrypt(stored).encode("utf-8"))
    except (ValueError, TypeError, UnicodeError):
        return None
    return hash_app_password(password) if matches else None


def same_app_password(student, password, *, connection):
    if student["app_password_hash"]:
        return app_password_matches(password, student["app_password_hash"])
    upgraded = upgrade_legacy_password(password, student["password"])
    if upgraded:
        db.execute("UPDATE students SET app_password_hash = %s, password = NULL WHERE id = %s",
                   (upgraded, student["id"]), connection=connection)
    return bool(upgraded)


def is_retired_admin(mssv: str) -> bool:
    return mssv.strip().casefold() == "admin"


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


def authenticate(request: Request) -> dict:
    student = read_session(request, activity=request.method in {"POST", "PATCH", "DELETE"})
    if student["login_method"] == "guest" or not student["mssv"] or is_retired_admin(student["mssv"]):
        raise HTTPException(403, {"success": False, "code": "student_session_required",
                                  "message": "Cần đăng nhập tài khoản sinh viên."})
    return student
