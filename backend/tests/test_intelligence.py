"""The twelve scenarios that prove NIVARA's evidence handling, routing and triage behave as documented."""

from datetime import timedelta

import pytest
from conftest import DADAR_EAST, KURLA, SION

from app.config import get_settings
from app.data.loader import get_pack
from app.risk.engine import ROAD_IMPASSABLE, ROAD_UNVERIFIED, compute
from app.risk.evidence import ASSOCIATE_MAX_M, ASSOCIATE_SLACK_M, assess
from app.services import weather
from app.services.store import get_store
from app.services.triage import priority
from app.utils.geo import point_segment_distance
from app.utils.timeutil import iso, utcnow

DRY = {"r1": 0.0, "r3": 0.0, "r24": 0.0, "state": "LIVE"}


def plain_segment():
    """A segment that is neither a bridge nor an underpass, plus a point lying on it."""
    pack = get_pack()
    for seg in pack.segments:
        if seg.bridge or seg.underpass or seg.length < 80 or not pack.drive_ok[seg.u] or not pack.drive_ok[seg.v]:
            continue
        a, b = seg.geom[0], seg.geom[1]
        mid = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
        if pack.zone_of(*mid):
            return seg, mid
    raise AssertionError("no suitable segment")


def report(iid, lat, lon, *, severity=2, status="UNVERIFIED", minutes_ago=5, reporter=None, category="WATERLOGGING", description=""):
    pack = get_pack()
    return {"id": iid, "lat": lat, "lon": lon, "zoneId": pack.zone_of(lat, lon), "severity": severity, "status": status,
            "category": category, "description": description, "reporterKey": reporter or iid,
            "createdAt": iso(utcnow() - timedelta(minutes=minutes_ago))}


# 1 ─ freshness
def test_freshness_lowers_the_relevance_of_older_reports():
    _, (lat, lon) = plain_segment()
    fresh = report("fresh", lat, lon, minutes_ago=5, reporter="a")
    old = report("old", lat + 0.02, lon, minutes_ago=600, reporter="b")  # far apart: no corroboration between them
    ev = assess(get_pack(), [fresh, old], utcnow())
    assert ev["fresh"].freshness > 0.95 and not ev["fresh"].stale
    assert ev["old"].freshness < 0.25 and ev["old"].stale
    assert ev["fresh"].influence > ev["old"].influence
    assert any("stale" in f["factor"] for f in ev["old"].factors)


# 2 ─ verification persists and raises confidence
def test_verification_persists_and_changes_evidence(client, responder):
    _, created, _ = client.call("POST", "/api/v1/incidents", {"lat": 19.04352, "lon": 72.86185, "severity": 2, "description": "Water near the bus stop"})
    assert created["status"] == "UNVERIFIED"
    _, before, _ = client.call("GET", f"/api/v1/incidents/{created['id']}")
    assert before["evidence"]["confidence"]["factors"][0]["factor"] == "Public report, not yet checked"
    responder.call("PATCH", f"/api/v1/incidents/{created['id']}/verify", {"decision": "VERIFIED"})
    _, after, _ = client.call("GET", f"/api/v1/incidents/{created['id']}")
    assert get_store().get_incident(created["id"])["status"] == "VERIFIED"
    assert after["evidence"]["confidence"]["score"] > before["evidence"]["confidence"]["score"]
    assert after["evidence"]["confidence"]["factors"][0]["factor"] == "Checked by a responder"
    assert after["audit"][0]["by"] == "test-responder"


# 3 ─ corroboration without double counting
def test_corroboration_counts_distinct_people_not_repeat_submissions():
    _, (lat, lon) = plain_segment()
    first = report("r1", lat, lon, reporter="alice")
    repeat = report("r2", lat + 0.0002, lon, reporter="alice")      # same person again, ~20 m away
    other = report("r3", lat, lon + 0.0003, reporter="bob")         # someone else, ~30 m away
    far = report("r4", lat + 0.01, lon, reporter="carol")           # ~1 km away
    ev = assess(get_pack(), [first, repeat, other, far], utcnow())
    assert ev["r1"].corroborating == 1 and ev["r1"].duplicates == 1
    assert ev["r3"].corroborating == 1
    assert ev["r4"].corroborating == 0 and ev["r4"].cluster != ev["r1"].cluster


def test_incompatible_depths_do_not_corroborate():
    _, (lat, lon) = plain_segment()
    ev = assess(get_pack(), [report("a", lat, lon, severity=1, reporter="x"), report("b", lat, lon, severity=4, reporter="y")], utcnow())
    assert ev["a"].corroborating == 0


# 4 ─ road association
def test_report_is_linked_to_its_road_and_not_to_distant_ones():
    pack = get_pack()
    seg, (lat, lon) = plain_segment()
    ev = assess(pack, [report("on-road", lat, lon)], utcnow())["on-road"]
    assert seg.id in ev.segments and ev.precision == "precise"
    px, py = pack.proj.xy(lat, lon)
    for sid in ev.segments:  # every linked road is within the documented limits
        pts = pack.seg_xy[sid]
        d = min(point_segment_distance(px, py, *pts[k], *pts[k + 1]) for k in range(len(pts) - 1))
        assert d <= min(ASSOCIATE_MAX_M, ev.snap_m + ASSOCIATE_SLACK_M) + 1e-6
    assert len(ev.segments) < len(pack.zone_segments[ev_zone(lat, lon)])


def ev_zone(lat, lon):
    return get_pack().zone_of(lat, lon)


# 5 ─ route comparison matches the graph
def test_route_figures_match_the_graph(client):
    _, body, _ = client.call("POST", "/api/v1/scenarios/simulate", {
        "scenario": {"rainfall": {"intensityMmHr": 75, "accumulated24hMm": 220}, "incidents": {"count": 6, "severity": 2}},
        "route": {"origin": DADAR_EAST, "destination": KURLA, "mode": "drive"}})
    route = body["route"]
    pack = get_pack()
    by_role = {r["role"]: r for r in route["routes"]}
    for r in route["routes"]:
        assert abs(sum(pack.segments[s].length for s in r["segmentIds"]) - r["lengthM"]) <= 1
    best, shortest = by_role["BALANCED"], by_role["SHORTEST"]
    assert shortest["lengthM"] <= min(r["lengthM"] for r in route["routes"])
    assert route["comparison"]["extraDistanceM"] == best["lengthM"] - shortest["lengthM"]
    assert best["exposure"] <= shortest["exposure"]
    assert route["comparison"]["deepWaterStretchesAvoided"] == shortest["floodBlockedSegments"] - best["floodBlockedSegments"]
    assert any("longer than the shortest route" in line for line in route["explanation"])


# 6 ─ road closure on the recommended route (also covered in test_routing_and_scenarios.py)
def test_closure_on_recommended_route_is_avoided_and_explained(client, responder):
    req = {"origin": DADAR_EAST, "destination": KURLA, "mode": "drive"}
    _, before, _ = client.call("POST", "/api/v1/routes", req)
    ids = next(r for r in before["routes"] if r["recommended"])["segmentIds"]
    target = ids[len(ids) // 2]
    responder.call("POST", "/api/v1/closures", {"segmentId": target, "reason": "Test"})
    _, after, _ = client.call("POST", "/api/v1/routes", req)
    assert all(target not in r["segmentIds"] for r in after["routes"])
    _, road, _ = client.call("GET", f"/api/v1/roads/{target}")
    assert road["condition"] == "CLOSED" and road["closure"]["createdBy"] == "test-responder"


# 7 ─ unverified evidence penalises but never closes
def test_unverified_report_penalises_without_blocking():
    pack = get_pack()
    seg, (lat, lon) = plain_segment()
    inc = report("u", lat, lon, severity=4, status="UNVERIFIED", reporter="z")
    state = compute(pack, DRY, [inc], set(), utcnow())
    assert seg.id not in state.blocked["drive"] and seg.id not in state.blocked["walk"]
    assert state.condition[seg.id] == ROAD_UNVERIFIED
    assert state.seg_rho[seg.id] > 0.3
    verified = compute(pack, DRY, [{**inc, "status": "VERIFIED"}], set(), utcnow())
    assert seg.id in verified.blocked["drive"] and verified.condition[seg.id] == ROAD_IMPASSABLE


# 8 ─ responder prioritisation is explainable
def test_prioritisation_orders_and_explains(client, responder, fresh_env):
    _, (lat, lon) = plain_segment()
    store = fresh_env
    urgent = [report(f"u{i}", lat + i * 0.0002, lon, severity=4, minutes_ago=5, reporter=f"p{i}") for i in range(3)]
    minor = report("minor", lat + 0.02, lon, severity=1, minutes_ago=200, reporter="q")
    for inc in urgent + [minor]:
        store.put_incident(inc)
    _, q, _ = responder.call("GET", "/api/v1/responder/queue")
    ranked = [it["incident"]["id"] for it in q["pending"]]
    assert ranked.index("minor") > max(ranked.index(u["id"]) for u in urgent)
    assert all("reporterKey" not in it["incident"] and it["incident"]["severityLabel"] for it in q["pending"])
    top = q["pending"][0]["priority"]
    assert top["band"] == "HIGH" and top["reason"].startswith("High priority: Above-waist water reported")
    assert "corroborating" in top["reason"]
    assert abs(sum(top["parts"].values()) - top["score"]) <= 1
    assert client.call("GET", "/api/v1/responder/queue")[0] == 401


def test_priority_parts_are_bounded():
    _, (lat, lon) = plain_segment()
    inc = report("x", lat, lon, severity=4, minutes_ago=0)
    p = priority(get_pack(), inc, assess(get_pack(), [inc], utcnow())["x"])
    assert 0 <= p["score"] <= 95 and p["parts"]["depth"] == 35


# 9 ─ shelter ranking responds to capacity and accessibility
def test_shelter_ranking_reflects_known_information(client):
    base = {"rainfall": {"intensityMmHr": 10, "accumulated24hMm": 30}}
    _, b, _ = client.call("POST", "/api/v1/scenarios/simulate", {"scenario": base, "sheltersFrom": SION})
    shelters = b["shelters"]["shelters"]
    second = shelters[1]
    assert all(not s["openConfirmed"] for s in shelters)
    assert all(any("not confirmed as open" in r for r in s["reasons"]) for s in shelters)
    boosted = {**base, "shelterOverrides": [{"id": second["id"], "capacity": 200, "occupancy": 20}]}
    _, a, _ = client.call("POST", "/api/v1/scenarios/simulate", {"scenario": boosted, "sheltersFrom": SION})
    after = next(s for s in a["shelters"]["shelters"] if s["id"] == second["id"])
    assert after["breakdown"]["capacity"] == 10 and after["score"] > second["score"]


# 10 ─ scenarios never touch persisted data, and live results come back unchanged
def test_scenario_leaves_live_state_intact(client, fresh_env):
    _, real, _ = client.call("POST", "/api/v1/incidents", {"lat": 19.04352, "lon": 72.86185, "severity": 2})
    _, live_before, _ = client.call("GET", "/api/v1/zones")
    client.call("POST", "/api/v1/scenarios/simulate", {"scenario": {
        "rainfall": {"intensityMmHr": 120, "accumulated24hMm": 400}, "incidents": {"count": 10, "severity": 4}, "closures": [1, 2, 3]}})
    _, live_after, _ = client.call("GET", "/api/v1/zones")
    assert [z["score"] for z in live_after["zones"]] == [z["score"] for z in live_before["zones"]]
    assert [i["id"] for i in fresh_env.list_incidents("mumbai-pilot", "0")] == [real["id"]]
    assert fresh_env.list_closures("mumbai-pilot") == []


# 11 ─ optional data source failing
def test_rain_outage_is_reported_and_everything_else_works(client, monkeypatch):
    get_settings().weather_enabled = True

    def boom(*_):
        raise OSError("network down")

    monkeypatch.setattr(weather, "_fetch", boom)
    status, zones, _ = client.call("GET", "/api/v1/zones")
    assert status == 200 and zones["rain"]["state"] == "UNAVAILABLE" and zones["rain"]["provenance"]["class"] == "UNAVAILABLE"
    assert all(z["confidence"]["level"] == "LOW" for z in zones["zones"])
    status, route, _ = client.call("POST", "/api/v1/routes", {"origin": SION, "destination": KURLA, "mode": "walk"})
    assert status == 200 and route["confidence"] == "LOW"
    assert route["routes"][0]["information"]["level"] == "INCOMPLETE"


def test_cached_rain_goes_stale_when_source_fails(client, monkeypatch):
    get_settings().weather_enabled = True
    get_store().put_weather(weather.weather_cell(19.04, 72.865), {"r1": 5.0, "r3": 5.0, "r24": 20.0, "fetchedAt": iso(utcnow() - timedelta(minutes=90)),
                             "observedAt": iso(utcnow() - timedelta(minutes=120)), "source": weather.SOURCE})
    monkeypatch.setattr(weather, "_fetch", lambda *_: (_ for _ in ()).throw(OSError("down")))
    _, zones, _ = client.call("GET", "/api/v1/zones")
    assert zones["rain"]["state"] == "STALE" and zones["rain"]["ageMin"] >= 90


# 12 ─ full citizen → responder → route workflow on one consistent state
@pytest.mark.parametrize("mode", ["drive"])
def test_full_workflow(client, responder, mode):
    seg, (lat, lon) = plain_segment()
    reports = []
    for n, ip in enumerate(["198.51.100.1", "198.51.100.2", "198.51.100.3"]):
        client.ip = ip  # three different people
        _, r, _ = client.call("POST", "/api/v1/incidents", {"lat": lat + n * 0.0001, "lon": lon, "severity": 3,
                                                            "description": "Waist-deep water, cars stuck"})
        reports.append(r)
    _, queue, _ = responder.call("GET", "/api/v1/responder/queue")
    top = queue["pending"][0]
    assert top["evidence"]["corroboration"]["reporters"] == 2 and seg.id in top["evidence"]["segments"]
    responder.call("PATCH", f"/api/v1/incidents/{top['incident']['id']}/verify", {"decision": "VERIFIED", "note": "Ward office confirmed"})
    _, road, _ = client.call("GET", f"/api/v1/roads/{seg.id}")
    assert road["condition"] == "CONFIRMED_DEEP_WATER" and mode in road["blockedFor"]
    pack = get_pack()
    a, b = pack.nodes[seg.u], pack.nodes[seg.v]
    _, route, _ = client.call("POST", "/api/v1/routes", {"origin": {"lat": a[0], "lon": a[1]}, "destination": {"lat": b[0], "lon": b[1]}, "mode": mode})
    if route["routes"]:
        best = next((r for r in route["routes"] if r["recommended"]), None)
        assert best is None or seg.id not in best["segmentIds"]
    _, ins, _ = client.call("GET", "/api/v1/insights")
    assert ins["reports"]["verified"] == 1 and ins["reports"]["corroborated"] >= 2 and ins["operations"]["reviewed"] == 1
    assert ins["roads"]["confirmedDeepWater"] >= 1
