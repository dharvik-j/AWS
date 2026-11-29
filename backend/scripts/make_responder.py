"""Create local development secrets in backend/.env (never commit it).

    py scripts/make_responder.py <username>

Generates a random password (printed once to YOUR terminal), stores only its
PBKDF2 hash in RESPONDERS_JSON, and creates a random TOKEN_SECRET if missing.
"""

from __future__ import annotations

import json
import secrets
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app.services.auth import hash_password  # noqa: E402

ENV = Path(__file__).resolve().parent.parent / ".env"


def main() -> None:
    username = sys.argv[1] if len(sys.argv) > 1 else "responder"
    lines = ENV.read_text(encoding="utf-8").splitlines() if ENV.exists() else []
    env = dict(line.split("=", 1) for line in lines if "=" in line and not line.startswith("#"))
    responders = json.loads(env.get("RESPONDERS_JSON", "{}"))
    password = secrets.token_urlsafe(12)
    responders[username] = hash_password(password)
    env["RESPONDERS_JSON"] = json.dumps(responders, separators=(",", ":"))
    env.setdefault("TOKEN_SECRET", secrets.token_hex(32))
    env.setdefault("STORE", "file")
    env.setdefault("ALLOWED_ORIGINS", "http://localhost:5173")
    ENV.write_text("\n".join(f"{k}={v}" for k, v in env.items()) + "\n", encoding="utf-8")
    secret_file = ENV.parent / ".localdata" / "responder-credentials.txt"
    secret_file.parent.mkdir(exist_ok=True)
    secret_file.write_text(f"username: {username}\npassword: {password}\n", encoding="utf-8")
    print(f"Responder '{username}' saved. Password written to {secret_file} (gitignored).")


if __name__ == "__main__":
    main()
