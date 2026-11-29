"""Responder authentication: PBKDF2 password hashes (server-side config) + HMAC-signed bearer tokens.

Responder accounts are configured as RESPONDERS_JSON = {"username": "pbkdf2_sha256$iters$salt_hex$hash_hex"}.
Plain-text passwords never appear in code, config or the frontend.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
import time

from app.config import get_settings

TOKEN_TTL_S = 8 * 3600
ITERATIONS = 120_000


def hash_password(password: str, iterations: int = ITERATIONS) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, iterations)
    return f"pbkdf2_sha256${iterations}${salt.hex()}${digest.hex()}"


def verify_password(password: str, encoded: str) -> bool:
    try:
        algo, iters, salt_hex, hash_hex = encoded.split("$")
        if algo != "pbkdf2_sha256":
            return False
        digest = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt_hex), int(iters))
        return hmac.compare_digest(digest.hex(), hash_hex)
    except (ValueError, TypeError):
        return False


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def _unb64(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def _secret() -> bytes:
    secret = get_settings().token_secret
    if len(secret) < 32:
        raise RuntimeError("TOKEN_SECRET is not configured")
    return secret.encode()


def issue_token(username: str) -> tuple[str, int]:
    exp = int(time.time()) + TOKEN_TTL_S
    payload = _b64(json.dumps({"sub": username, "role": "responder", "exp": exp}, separators=(",", ":")).encode())
    sig = _b64(hmac.new(_secret(), payload.encode(), hashlib.sha256).digest())
    return f"{payload}.{sig}", exp


def verify_token(token: str) -> dict | None:
    try:
        payload, sig = token.split(".")
        expected = _b64(hmac.new(_secret(), payload.encode(), hashlib.sha256).digest())
        if not hmac.compare_digest(sig, expected):
            return None
        claims = json.loads(_unb64(payload))
        if claims.get("role") != "responder" or claims.get("exp", 0) < time.time():
            return None
        if claims.get("sub") not in get_settings().responders:
            return None
        return claims
    except (ValueError, json.JSONDecodeError, RuntimeError):
        return None


def authenticate(username: str, password: str) -> bool:
    encoded = get_settings().responders.get(username)
    if encoded is None:
        # constant-ish time: still run a hash
        hashlib.pbkdf2_hmac("sha256", password.encode(), b"0" * 16, ITERATIONS)
        return False
    return verify_password(password, encoded)


def client_key(ip: str) -> str:
    """Daily-rotating salted hash of the client IP, used only for rate limiting and corroboration."""
    day = time.strftime("%Y-%m-%d", time.gmtime())
    secret = get_settings().token_secret or "dev-only"
    return hmac.new(f"{secret}:{day}".encode(), ip.encode(), hashlib.sha256).hexdigest()[:20]
