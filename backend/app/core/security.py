import base64
import hashlib
import json
import re
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any

import jwt
import pyotp
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from cryptography.fernet import Fernet

from app.core.config import get_settings

_ph = PasswordHasher(time_cost=3, memory_cost=65536, parallelism=4)

# SRS v1.0 (M02 / TS-002): >= 12 chars with uppercase, lowercase, digit, and special character
PASSWORD_REGEX = re.compile(r"^(?=.*[a-z])(?=.*[A-Z])(?=.*\d)(?=.*[^A-Za-z0-9]).{12,}$")


def validate_password_complexity(password: str) -> bool:
    """FR-012 / TS-002: >= 12 chars with uppercase, lowercase, digit, and symbol."""
    return bool(PASSWORD_REGEX.match(password))


def hash_password(password: str) -> str:
    return _ph.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return _ph.verify(password_hash, password)
    except VerifyMismatchError:
        return False


def check_password_not_reused(password: str, history: list[str], keep_last: int = 5) -> bool:
    """SRS M02 / TS-002: Reject if password matches any of the last 5 historical password hashes."""
    recent = list(history or [])[-keep_last:]
    return not any(verify_password(password, old_hash) for old_hash in recent)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def compute_audit_row_hash(prev_hash: str, entry: dict[str, Any]) -> str:
    """SRS M02 / TS-010: SHA-256(prev_hash || canonical JSON) for tamper-evident audit chain."""
    canonical = json.dumps(entry, sort_keys=True, separators=(",", ":"), default=str)
    material = f"{prev_hash}|{canonical}".encode("utf-8")
    return hashlib.sha256(material).hexdigest()


def _get_fernet() -> Fernet:
    settings = get_settings()
    if settings.MFA_ENCRYPTION_KEY:
        key_bytes = settings.MFA_ENCRYPTION_KEY.encode("utf-8")
        try:
            return Fernet(key_bytes)
        except Exception:
            pass
    digest = hashlib.sha256(settings.JWT_SECRET_KEY.encode("utf-8")).digest()
    return Fernet(base64.urlsafe_b64encode(digest))


def encrypt_secret(plaintext: str) -> str:
    return _get_fernet().encrypt(plaintext.encode("utf-8")).decode("utf-8")


def decrypt_secret(ciphertext: str) -> str:
    return _get_fernet().decrypt(ciphertext.encode("utf-8")).decode("utf-8")


def generate_totp_secret() -> str:
    return pyotp.random_base32()


def verify_totp_code(secret_plain: str, code: str) -> bool:
    totp = pyotp.TOTP(secret_plain)
    return totp.verify(code.strip(), valid_window=1)


def get_totp_provisioning_uri(secret_plain: str, email: str) -> str:
    return pyotp.TOTP(secret_plain).provisioning_uri(name=email, issuer_name="ICT BMC SME-ERP")


def generate_backup_codes(count: int = 8) -> list[str]:
    return [secrets.token_hex(4).upper() for _ in range(count)]


def create_access_token(payload: dict[str, Any]) -> str:
    settings = get_settings()
    now = datetime.now(timezone.utc)
    # SRS SEC: JWT lifetime <= 15 minutes
    ttl_min = min(settings.JWT_ACCESS_TTL_MIN, 15)
    exp = now + timedelta(minutes=ttl_min)
    to_encode = {
        **payload,
        "type": "access",
        "iat": int(now.timestamp()),
        "exp": int(exp.timestamp()),
        "jti": secrets.token_hex(16),
    }
    if "company_id" in to_encode and "cid" not in to_encode:
        to_encode["cid"] = to_encode["company_id"]
    if "tenant_id" in to_encode and "tid" not in to_encode:
        to_encode["tid"] = to_encode["tenant_id"]
    return jwt.encode(to_encode, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def decode_access_token(token: str) -> dict[str, Any]:
    settings = get_settings()
    data = jwt.decode(token, settings.JWT_SECRET_KEY, algorithms=[settings.JWT_ALGORITHM])
    if data.get("type") != "access":
        raise jwt.InvalidTokenError("Invalid token type")
    return data


def generate_refresh_token() -> str:
    return secrets.token_urlsafe(48)
