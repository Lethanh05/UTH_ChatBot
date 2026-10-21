"""Interoperability checks against the original Node crypto/JWT formats."""

import base64
import hashlib
import hmac
import json
import subprocess
import time

from server import security


def test_existing_aes_format_is_bidirectionally_compatible(monkeypatch):
    monkeypatch.setattr(security, "settings", type("Config", (), {"encryption_key": "0123456789abcdef0123456789abcdef"})())
    password = "Mật khẩu thử nghiệm 🔐"
    node = """
const c = require('crypto');
const [op, value] = JSON.parse(require('fs').readFileSync(0, 'utf8'));
const key = Buffer.from('0123456789abcdef0123456789abcdef');
if (op === 'encrypt') {
  const iv = Buffer.alloc(16, 7);
  const cipher = c.createCipheriv('aes-256-cbc', key, iv);
  console.log(iv.toString('hex') + ':' + Buffer.concat([cipher.update(value), cipher.final()]).toString('hex'));
} else {
  const [iv, data] = value.split(':');
  const cipher = c.createDecipheriv('aes-256-cbc', key, Buffer.from(iv, 'hex'));
  console.log(Buffer.concat([cipher.update(Buffer.from(data, 'hex')), cipher.final()]).toString('utf8'));
}
"""
    def original(op, value):
        return subprocess.run(["node", "-e", node], input=json.dumps([op, value]),
                              capture_output=True, text=True, encoding="utf-8", check=True).stdout.strip()
    assert security.decrypt(original("encrypt", password)) == password
    assert original("decrypt", security.encrypt(password)) == password


def test_existing_hs256_token_is_accepted(monkeypatch):
    key = "compatibility-test-signing-secret-32-bytes"
    monkeypatch.setattr(security, "settings", type("Config", (), {"jwt_secret": key})())
    def encode(value):
        return base64.urlsafe_b64encode(json.dumps(value, separators=(",", ":")).encode()).rstrip(b"=")
    header = encode({"alg": "HS256", "typ": "JWT"})
    payload = encode({"id": 12, "mssv": "student", "display_name": "Test", "exp": int(time.time()) + 3600})
    message = header + b"." + payload
    signature = base64.urlsafe_b64encode(hmac.new(key.encode(), message, hashlib.sha256).digest()).rstrip(b"=")
    assert security._decode((message + b"." + signature).decode())["id"] == 12


def test_legacy_bcrypt_passwords_still_work():
    import bcrypt
    hashed = bcrypt.hashpw(b"legacy-password", bcrypt.gensalt()).decode()
    assert security.legacy_password_matches("legacy-password", hashed)
    assert not security.legacy_password_matches("wrong", hashed)
