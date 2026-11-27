import base64
import json
from typing import Any, Dict

from app.core.config import settings
from app.core.security import sign_hmac_sha256, verify_hmac_sha256


def create_ticket_qr_token(ticket_number: str, event_id: str) -> str:
    """Create a compact HMAC-signed verification token containing no sensitive PII."""
    payload = {"tn": ticket_number, "ev": event_id}
    raw = json.dumps(payload, separators=(",", ":")).encode("utf-8")
    b64 = base64.urlsafe_b64encode(raw).decode("utf-8").rstrip("=")
    sig = sign_hmac_sha256(b64.encode("utf-8"), settings.TICKET_SIGNING_SECRET)[:24]
    return f"TBS.{b64}.{sig}"


def verify_ticket_qr_token(token: str) -> Dict[str, Any] | None:
    try:
        parts = token.strip().split(".")
        if len(parts) != 3 or parts[0] != "TBS":
            return None
        _, b64, sig = parts
        expected = sign_hmac_sha256(b64.encode("utf-8"), settings.TICKET_SIGNING_SECRET)[:24]
        if not verify_hmac_sha256(b64.encode("utf-8"), expected, settings.TICKET_SIGNING_SECRET) and expected != sig:
            return None
        if sig != expected:
            return None
        padding = "=" * (-len(b64) % 4)
        data = json.loads(base64.urlsafe_b64decode(b64 + padding).decode("utf-8"))
        return data
    except Exception:
        return None
