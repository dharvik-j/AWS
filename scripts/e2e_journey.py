"""End-to-end user journey against a running JalRakshak API (local or AWS).

    py scripts/e2e_journey.py --api http://localhost:8000
    py scripts/e2e_journey.py --api https://<function-url> --web https://main.<app>.amplifyapp.com \
        --credentials .deploy/responder-credentials.txt

Creates one clearly-labelled test report and REJECTS it at the end (rejected
reports are hidden from the map), so a live deployment is left clean.
Standard library only. Exits non-zero on the first failed check.
"""

from __future__ import annotations

import argparse
import json
import sys
import urllib.error
import urllib.request
from pathlib import Path

DADAR_EAST = {"lat": 19.01625, "lon": 72.85223}
KURLA = {"lat": 19.06528, "lon": 72.87938}
SION = {"lat": 19.04652, "lon": 72.86328}
REPORT_AT = {"lat": 19.04352, "lon": 72.86185}

results: list[tuple[str, bool, str]] = []


def call(base, method, path, body=None, token=None, expect=None):
    headers = {"Content-Type": "application/json", "User-Agent": "jalrakshak-e2e/1.0"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(base.rstrip("/") + path, data=json.dumps(body).encode() if body is not None else None,
                                 headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            status, data = r.status, json.loads(r.read() or b"null")
    except urllib.error.HTTPError as e:
        status, data = e.code, json.loads(e.read() or b"null")
    if expect is not None and status != expect:
        raise AssertionError(f"{method} {path} -> {status}, expected {expect}: {data}")
    return status, data


def check(name, fn):
    try:
        detail = fn() or ""
        results.append((name, True, detail))
        print(f"PASS  {name}  {detail}")
    except Exception as err:  # noqa: BLE001
        results.append((name, False, str(err)))
        print(f"FAIL  {name}  {err}")
        summary()
        sys.exit(1)


def summary():
    ok = sum(1 for _, p, _ in results if p)
    print(f"\n{ok}/{len(results)} checks passed")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--api", required=True)
    ap.add_argument("--web")
    ap.add_argument("--credentials", help="file with 'username: x' and 'password: y' lines")
    a = ap.parse_args()
    api = a.api
    state: dict = {}

    check("health", lambda: call(api, "GET", "/health", expect=200)[1]["status"])

    def zones():
        z = call(api, "GET", "/api/v1/zones", expect=200)[1]
        assert len(z["zones"]) > 100 and z["rain"]["state"] in ("LIVE", "STALE", "UNAVAILABLE")
        return f"{len(z['zones'])} zones, rain {z['rain']['state']}"
    check("zones + live rainfall provenance", zones)

    def submit():
        _, inc = call(api, "POST", "/api/v1/incidents", {**REPORT_AT, "severity": 2, "category": "WATERLOGGING",
                                                          "description": "Automated end-to-end test report"}, expect=201)
        assert inc["status"] == "UNVERIFIED"
        state["incident"] = inc["id"]
        return inc["id"]
    check("submit citizen report (UNVERIFIED)", submit)

    def persisted():
        _, listing = call(api, "GET", "/api/v1/incidents", expect=200)
        assert any(i["id"] == state["incident"] for i in listing["incidents"])
        _, one = call(api, "GET", f"/api/v1/incidents/{state['incident']}", expect=200)
        return f"status {one['status']}"
    check("report persisted and listed", persisted)

    check("verification requires auth",
          lambda: str(call(api, "PATCH", f"/api/v1/incidents/{state['incident']}/verify", {"decision": "VERIFIED"}, expect=401)[0]))

    def simulate():
        light = call(api, "POST", "/api/v1/scenarios/simulate", {"scenario": {"rainfall": {"intensityMmHr": 5, "accumulated24hMm": 20}}}, expect=200)[1]
        heavy = call(api, "POST", "/api/v1/scenarios/simulate", {"scenario": {"rainfall": {"intensityMmHr": 90, "accumulated24hMm": 300},
                                                                              "incidents": {"count": 8, "severity": 3}}}, expect=200)[1]
        assert heavy["mode"] == "SIMULATED"
        lo = light["summary"]["HIGH"] + light["summary"]["CRITICAL"]
        hi = heavy["summary"]["HIGH"] + heavy["summary"]["CRITICAL"]
        assert hi > lo, (lo, hi)
        return f"High+Critical zones {lo} -> {hi}"
    check("rainfall scenario raises risk", simulate)

    def reroute():
        req = {"origin": DADAR_EAST, "destination": KURLA, "mode": "drive"}
        _, r1 = call(api, "POST", "/api/v1/routes", req, expect=200)
        best = next(r for r in r1["routes"] if r["recommended"])
        target = best["segmentIds"][len(best["segmentIds"]) // 2]
        scenario = {"rainfall": {"intensityMmHr": 0, "accumulated24hMm": 0}, "closures": [target]}
        _, r2 = call(api, "POST", "/api/v1/routes", {**req, "scenario": scenario}, expect=200)
        best2 = next(r for r in r2["routes"] if r["recommended"])
        assert target not in best2["segmentIds"]
        return f"closed segment {target}; {best['etaMin']} -> {best2['etaMin']} min"
    check("closing a road on the route reroutes", reroute)

    def shelters():
        _, s = call(api, "GET", f"/api/v1/shelters?lat={SION['lat']}&lon={SION['lon']}&mode=walk", expect=200)
        assert s["shelters"] and s["shelters"][0]["reasons"]
        return f"top: {s['shelters'][0]['name']} ({s['shelters'][0]['score']})"
    check("shelter ranking", shelters)

    if a.credentials:
        creds = dict(line.split(": ", 1) for line in Path(a.credentials).read_text().strip().splitlines())

        def login():
            _, t = call(api, "POST", "/api/v1/auth/login", {"username": creds["username"], "password": creds["password"]}, expect=200)
            state["token"] = t["token"]
            return "token issued"
        check("responder login", login)

        def reject():
            _, inc = call(api, "PATCH", f"/api/v1/incidents/{state['incident']}/verify",
                          {"decision": "REJECTED", "note": "Automated test report"}, token=state["token"], expect=200)
            assert inc["status"] == "REJECTED"
            return "test report rejected (hidden from map)"
        check("responder review persists", reject)

    if a.web:
        def web():
            req = urllib.request.Request(a.web, headers={"User-Agent": "jalrakshak-e2e/1.0"})
            with urllib.request.urlopen(req, timeout=30) as r:
                html = r.read().decode("utf-8", "replace")
            assert r.status == 200 and "JalRakshak" in html
            return "frontend served"
        check("frontend reachable", web)

    summary()


if __name__ == "__main__":
    main()
