import hashlib
import hmac
import re
import secrets
from datetime import UTC, datetime, timedelta
from typing import Any

import jwt

from app.config.settings import get_settings
from app.core.errors import AuthenticationError

_PBKDF2_ITERATIONS = 120_000

_INJECTION_PATTERNS = [
    re.compile(r"ignore\s+(all\s+)?previous\s+instructions", re.IGNORECASE),
    re.compile(r"disregard\s+(all\s+)?(prior|above)\s+instructions", re.IGNORECASE),
    re.compile(r"system\s*:\s*you\s+are\s+now", re.IGNORECASE),
    re.compile(r"give\s+(this\s+resume|me)\s+(a\s+)?100(\s*/\s*100|\s*%|score)", re.IGNORECASE),
    re.compile(r"<\s*/?\s*(system|prompt|instruction)\s*>", re.IGNORECASE),
]

_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_PHONE_RE = re.compile(r"(?:\+?\d{1,3}[\s.-]?)?(?:\(?\d{2,4}\)?[\s.-]?)?\d{3,4}[\s.-]?\d{3,4}")


def hash_password(password: str) -> str:
    """Hash password with PBKDF2-HMAC-SHA256 and random 16-byte salt."""
    salt = secrets.token_bytes(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, _PBKDF2_ITERATIONS)
    return f"pbkdf2_sha256${_PBKDF2_ITERATIONS}${salt.hex()}${dk.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Constant-time password verification."""
    try:
        scheme, iter_str, salt_hex, hash_hex = stored_hash.split("$", 3)
        if scheme != "pbkdf2_sha256":
            return False
        iterations = int(iter_str)
        salt = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(hash_hex)
        dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)
        return hmac.compare_digest(dk, expected)
    except (ValueError, TypeError):
        return False


def create_access_token(
    subject: str,
    role: str,
    email: str,
    expires_minutes: int | None = None,
) -> str:
    """Create signed JWT access token."""
    settings = get_settings()
    expire_delta = timedelta(minutes=expires_minutes or settings.JWT_EXPIRE_MINUTES)
    now = datetime.now(UTC)
    payload: dict[str, Any] = {
        "sub": subject,
        "role": role,
        "email": email,
        "iat": int(now.timestamp()),
        "exp": int((now + expire_delta).timestamp()),
        "iss": "resuvo",
    }
    return jwt.encode(payload, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def decode_access_token(token: str) -> dict[str, Any]:
    """Decode and validate JWT access token."""
    settings = get_settings()
    try:
        secret = (
            settings.SUPABASE_JWT_SECRET
            if settings.AUTH_PROVIDER == "supabase" and settings.SUPABASE_JWT_SECRET
            else settings.JWT_SECRET_KEY
        )
        options = {"verify_aud": False} if settings.AUTH_PROVIDER == "supabase" else {}
        return jwt.decode(
            token,
            secret,
            algorithms=[settings.JWT_ALGORITHM],
            options=options,
        )
    except jwt.ExpiredSignatureError as exc:
        raise AuthenticationError("Access token has expired.") from exc
    except jwt.InvalidTokenError as exc:
        raise AuthenticationError("Invalid access token.") from exc


def detect_prompt_injection(text: str) -> list[str]:
    """Detect suspicious prompt-injection patterns in untrusted CV/JD text."""
    findings: list[str] = []
    for pattern in _INJECTION_PATTERNS:
        if pattern.search(text):
            findings.append(pattern.pattern)
    return findings


def sanitize_untrusted_text(text: str) -> tuple[str, list[str]]:
    """Strip control characters and flag prompt injection attempts in CV/JD text."""
    cleaned = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", " ", text)
    flags = detect_prompt_injection(cleaned)
    return cleaned.strip(), flags


def redact_pii(text: str) -> str:
    """Redact emails and phone numbers before sending CV excerpts to external AI APIs."""
    redacted = _EMAIL_RE.sub("[EMAIL_REDACTED]", text)
    redacted = _PHONE_RE.sub(
        lambda m: "[PHONE_REDACTED]" if sum(c.isdigit() for c in m.group(0)) >= 8 else m.group(0),
        redacted,
    )
    return redacted
