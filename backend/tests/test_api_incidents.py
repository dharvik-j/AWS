from conftest import SION

REPORT = {"lat": 19.04352, "lon": 72.86185, "severity": 2, "category": "WATERLOGGING", "description": "Knee deep"}


def test_health(client):
    status, body, headers = client.call("GET", "/health")
    assert status == 200 and body["status"] == "ok"
    assert headers["X-Request-Id"]
    assert headers["Access-Control-Allow-Origin"] == "http://localhost:5173"


def test_unknown_route_and_method(client):
    assert client.call("GET", "/api/v1/nope")[0] == 404
    assert client.call("DELETE", "/api/v1/zones")[0] == 405


def test_create_incident_persists_as_unverified(client, fresh_env):
    status, body, _ = client.call("POST", "/api/v1/incidents", REPORT)
    assert status == 201, body
    assert body["status"] == "UNVERIFIED"
    assert body["provenance"]["class"] == "COMMUNITY_REPORTED"
    assert "reporterKey" not in body
    stored = fresh_env.get_incident(body["id"])
    assert stored is not None and stored["severity"] == 2 and stored["zoneId"] == body["zoneId"]
    status, listing, _ = client.call("GET", "/api/v1/incidents")
    assert status == 200 and listing["incidents"][0]["id"] == body["id"]


def test_incident_validation_errors(client):
    status, body, _ = client.call("POST", "/api/v1/incidents", {**REPORT, "severity": 7, "extra": 1})
    assert status == 400
    fields = {d["field"] for d in body["error"]["details"]}
    assert {"severity", "extra"} <= fields
    assert client.call("POST", "/api/v1/incidents", {"lat": 19.04})[0] == 400
    assert client.call("POST", "/api/v1/incidents", {**REPORT, "lat": 40.0, "lon": 100.0})[0] == 422  # outside India
    assert client.call("POST", "/api/v1/incidents", {**REPORT, "website": "spam"})[0] == 400
    assert client.call("POST", "/api/v1/incidents", {**REPORT, "description": "x" * 400})[0] == 400


def test_invalid_json_body(client):
    from app.api.http import Request
    from app.api.routes import router

    resp = router.dispatch(Request("POST", "/api/v1/incidents", {}, {}, b"{not json", "1.1.1.1"))
    assert resp.status == 400 and resp.body["error"]["code"] == "INVALID_JSON"


def test_rate_limit(client):
    for _ in range(6):
        assert client.call("POST", "/api/v1/incidents", REPORT)[0] == 201
    status, body, headers = client.call("POST", "/api/v1/incidents", REPORT)
    assert status == 429 and "Retry-After" in headers


def test_verify_requires_responder(client, responder):
    _, created, _ = client.call("POST", "/api/v1/incidents", REPORT)
    path = f"/api/v1/incidents/{created['id']}/verify"
    assert client.call("PATCH", path, {"decision": "VERIFIED"})[0] == 401
    assert client.call("PATCH", path, {"decision": "VERIFIED"}, auth_token="forged.token")[0] == 401
    status, body, _ = responder.call("PATCH", path, {"decision": "VERIFIED", "note": "Confirmed by ward office"})
    assert status == 200 and body["status"] == "VERIFIED" and body["reviewedBy"] == "test-responder"
    assert body["provenance"]["class"] == "VERIFIED"
    assert responder.call("PATCH", path, {"decision": "REJECTED"})[0] == 409
    _, detail, _ = client.call("GET", f"/api/v1/incidents/{created['id']}")
    assert detail["audit"][0]["action"] == "VERIFIED"


def test_reject_and_unknown_incident(client, responder):
    _, created, _ = client.call("POST", "/api/v1/incidents", REPORT)
    status, body, _ = responder.call("PATCH", f"/api/v1/incidents/{created['id']}/verify", {"decision": "REJECTED"})
    assert status == 200 and body["status"] == "REJECTED"
    assert responder.call("PATCH", "/api/v1/incidents/000/verify", {"decision": "VERIFIED"})[0] == 404
    assert responder.call("PATCH", f"/api/v1/incidents/{created['id']}/verify", {"decision": "MAYBE"})[0] == 400


def test_login_failures(client):
    assert client.call("POST", "/api/v1/auth/login", {"username": "test-responder", "password": "wrong"})[0] == 401
    assert client.call("POST", "/api/v1/auth/login", {"username": "nobody", "password": "x"})[0] == 401
    assert client.call("GET", "/api/v1/auth/me")[0] == 401


def test_demo_reset_seeds_labelled_incidents(responder, client):
    _, real, _ = client.call("POST", "/api/v1/incidents", REPORT)
    status, body, _ = responder.call("POST", "/api/v1/demo/reset")
    assert status == 200 and body["seeded"] >= 5
    assert all(i["provenance"]["class"] == "SIMULATED" for i in body["incidents"])
    responder.call("POST", "/api/v1/demo/reset")
    _, listing, _ = client.call("GET", "/api/v1/incidents")
    ids = [i["id"] for i in listing["incidents"]]
    assert real["id"] in ids  # real reports survive a reset
    assert sum(1 for i in listing["incidents"] if i["source"] == "DEMO_SEED") == body["seeded"]


def test_shelters_endpoint(client):
    status, body, _ = client.call("GET", "/api/v1/shelters", query={"lat": str(SION["lat"]), "lon": str(SION["lon"])})
    assert status == 200 and body["shelters"]
    first = body["shelters"][0]
    assert first["rank"] == 1 and first["reasons"] and first["capacity"] is None
    assert any("capacity unknown" in r for r in first["reasons"])
