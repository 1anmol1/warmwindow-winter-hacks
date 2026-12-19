"""HMAC-signed capability tokens and session-scoped coordinator authorization."""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
import time
from typing import Any, Dict, Optional

from .config import settings


def _b64e(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _b64d(encoded: str) -> bytes:
    padding = "=" * (-len(encoded) % 4)
    return base64.urlsafe_b64decode(encoded + padding)


def hash_secret(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def verify_hash(value: str, expected_hash: str) -> bool:
    return hmac.compare_digest(hash_secret(value), expected_hash)


def sign_token(payload: Dict[str, Any], ttl_seconds: int = 86_400) -> str:
    body = dict(payload)
    body["exp"] = int(time.time()) + ttl_seconds
    raw = json.dumps(body, separators=(",", ":"), sort_keys=True).encode("utf-8")
    sig = hmac.new(settings.session_secret.encode("utf-8"), raw, hashlib.sha256).digest()
    return f"{_b64e(raw)}.{_b64e(sig)}"


def verify_token(token: Optional[str]) -> Optional[Dict[str, Any]]:
    if not token or "." not in token:
        return None
    parts = token.split(".")
    if len(parts) != 2:
        return None
    try:
        raw = _b64d(parts[0])
        sig = _b64d(parts[1])
        expected = hmac.new(settings.session_secret.encode("utf-8"), raw, hashlib.sha256).digest()
        if not hmac.compare_digest(sig, expected):
            return None
        data = json.loads(raw.decode("utf-8"))
        if int(data.get("exp", 0)) < int(time.time()):
            return None
        return data
    except Exception:
        return None


def make_reservation_token(ref: str, session_id: str, venue_id: str) -> str:
    return sign_token({"kind": "reservation", "ref": ref, "sid": session_id, "vid": venue_id}, ttl_seconds=172_800)


def make_coordinator_token(session_id: str, scope: str = "demo_session") -> str:
    return sign_token({"kind": "coordinator", "sid": session_id, "scope": scope}, ttl_seconds=28_800)


def is_valid_session_id(value: str | None) -> bool:
    if not value:
        return False
    # "live" is the shared cross-device partition (aligned with EventBridge sweep).
    if value == "live":
        return True
    if len(value) < 8 or len(value) > 48:
        return False
    return all(ch.isalnum() or ch in ("-", "_") for ch in value)


def generate_session_id() -> str:
    return "s-" + secrets.token_hex(8)


def generate_reference() -> str:
    alphabet = "23456789ABCDEFGHJKLMNPQRSTUVWXYZ"
    return "WW-" + "".join(secrets.choice(alphabet) for _ in range(8))


def generate_manage_key() -> str:
    return secrets.token_urlsafe(12)
