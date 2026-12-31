"""密碼雜湊（標準函式庫 scrypt）與跨站請求檢查。"""

import hashlib
import hmac
import secrets
from urllib.parse import urlsplit

from fastapi import Request


def _scrypt(password: str, salt: bytes) -> str:
    return hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1).hex()


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    return f"{salt.hex()}${_scrypt(password, salt)}"


def verify_password(password: str, password_hash: str) -> bool:
    salt, expected = password_hash.split("$")
    return hmac.compare_digest(_scrypt(password, bytes.fromhex(salt)), expected)


def is_cross_site_post(request: Request) -> bool:
    """SameSite=Lax cookie 之外的第二道 CSRF 防線：瀏覽器送出的 Origin 必須與本站主機相同。"""
    origin = request.headers.get("origin")
    if request.method != "POST" or origin is None:
        return False
    return urlsplit(origin).netloc != request.headers.get("host")
