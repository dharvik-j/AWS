"""Build the exact Lambda zip the deploy script uploads, unpack it in isolation and invoke it.

    py scripts/check_lambda_package.py

Catches packaging mistakes (missing modules, missing city-pack files, imports that
only work from the repo) before they reach AWS. Uses the in-memory store; needs no
credentials and no network.
"""

from __future__ import annotations

import importlib.util
import io
import json
import os
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

PROBE = r"""
import json, sys
sys.path.insert(0, '.')
from app.handler import lambda_handler

def call(method, path, body=None):
    event = {'rawPath': path, 'requestContext': {'http': {'method': method, 'sourceIp': '203.0.113.9'}},
             'headers': {}, 'body': json.dumps(body) if body is not None else None}
    r = lambda_handler(event, None)
    return r['statusCode'], json.loads(r['body'])

checks = [
    ('health', call('GET', '/health')[0] == 200),
    ('zones', len(call('GET', '/api/v1/zones')[1]['zones']) > 100),
    ('report', call('POST', '/api/v1/incidents', {'lat': 19.04352, 'lon': 72.86185, 'severity': 2})[0] == 201),
    ('route', call('POST', '/api/v1/routes', {'origin': {'lat': 19.01625, 'lon': 72.85223},
                                              'destination': {'lat': 19.06528, 'lon': 72.87938}, 'mode': 'drive'})[0] == 200),
    ('outside area', call('POST', '/api/v1/incidents', {'lat': 28.6, 'lon': 77.2, 'severity': 2})[0] == 422),
]
print(json.dumps(checks))
"""


def main() -> int:
    spec = importlib.util.spec_from_file_location("deploy", ROOT / "infrastructure" / "deploy" / "deploy.py")
    deploy = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(deploy)
    data, digest = deploy.build_lambda_zip()
    print(f"package {len(data) // 1024} KB ({digest})")
    with tempfile.TemporaryDirectory() as tmp:
        zipfile.ZipFile(io.BytesIO(data)).extractall(tmp)
        env = {**os.environ, "STORE": "memory", "WEATHER_ENABLED": "false", "TOKEN_SECRET": "x" * 64}
        # -I: isolated mode, so nothing from the repo or site-packages leaks into the check
        out = subprocess.run([sys.executable, "-I", "-c", PROBE], cwd=tmp, env=env, capture_output=True, text=True)
    if out.returncode != 0:
        print(out.stderr)
        return 1
    results = json.loads(out.stdout.strip().splitlines()[-1])
    for name, ok in results:
        print(f"{'PASS' if ok else 'FAIL'}  {name}")
    return 0 if all(ok for _, ok in results) else 1


if __name__ == "__main__":
    sys.exit(main())
