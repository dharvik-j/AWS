"""Local development server: same router as Lambda, JSON-file persistence.

    py -m app.local_server            (from the backend/ folder)

Reads backend/.env if present (KEY=VALUE lines). Never commit .env.
"""

from __future__ import annotations

import json
import logging
import os
import sys
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))


def _load_env() -> None:
    env = BACKEND / ".env"
    if env.exists():
        for line in env.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip())
    os.environ.setdefault("STORE", "file")
    os.environ.setdefault("FILE_STORE_PATH", str(BACKEND / ".localdata" / "store.json"))


_load_env()

from app.api.http import Request  # noqa: E402  (after env is loaded)
from app.api.routes import router  # noqa: E402


class Handler(BaseHTTPRequestHandler):
    def _serve(self):
        parsed = urllib.parse.urlparse(self.path)
        length = int(self.headers.get("content-length") or 0)
        req = Request(
            method=self.command,
            path=parsed.path,
            query={k: v[-1] for k, v in urllib.parse.parse_qs(parsed.query).items()},
            headers={k.lower(): v for k, v in self.headers.items()},
            body=self.rfile.read(length) if length else b"",
            source_ip=self.client_address[0],
        )
        resp = router.dispatch(req)
        payload = b"" if resp.status == 204 else json.dumps(resp.body).encode()
        self.send_response(resp.status)
        for k, v in resp.headers.items():
            self.send_header(k, v)
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    do_GET = do_POST = do_PATCH = do_DELETE = do_OPTIONS = _serve

    def log_message(self, fmt, *args):  # request logs come from the router
        pass


def main():
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    port = int(os.environ.get("PORT", "8000"))
    print(f"JalRakshak API on http://localhost:{port}  (store={os.environ.get('STORE')})")
    ThreadingHTTPServer(("127.0.0.1", port), Handler).serve_forever()


if __name__ == "__main__":
    main()
