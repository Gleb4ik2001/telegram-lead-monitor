from __future__ import annotations

import re
from typing import Any

_TOKEN_RE = re.compile(r"\b\d{6,12}:[A-Za-z0-9_-]{20,}\b")
_BEARER_RE = re.compile(r"(?i)(authorization\s*[:=]\s*bearer\s+)[^\s]+")
_KV_SECRET_RE = re.compile(
    r"(?i)\b(telegram_bot_token|telegram_api_hash|api_hash|session_string|password)\s*=\s*[^\s,;]+"
)


def redact_text(value: str) -> str:
    """Mask tokens, credentials, and secret headers before logging or output."""
    redacted = _TOKEN_RE.sub("<REDACTED_BOT_TOKEN>", value)
    redacted = _BEARER_RE.sub(r"\1<REDACTED>", redacted)
    redacted = _KV_SECRET_RE.sub(r"\1=<REDACTED>", redacted)
    return redacted


def sanitize_dict_presence(data: dict[str, Any]) -> dict[str, Any]:
    """Return safe diagnostic metadata without exposing raw values."""
    safe: dict[str, Any] = {}
    for key, val in data.items():
        if any(marker in key.lower() for marker in ("token", "hash", "secret", "password", "session")):
            safe[f"{key}_present"] = bool(val)
        else:
            safe[key] = val
    return safe