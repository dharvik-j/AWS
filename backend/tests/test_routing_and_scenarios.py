import heapq

from conftest import DADAR_EAST, KURLA, SION

from app.data.loader import get_pack
from app.risk.engine import compute
from app.routing.router import ALPHA_RECOMMENDED, _edge_cost, astar, snap
from app.utils.timeutil import utcnow

DRY = {"r1": 0.0, "r3": 0.0, "r24": 0.0, "state": "LIVE"}
HEAVY_SCENARIO = {"rainfall": {"intensityMmHr": 80, "accumulated24hMm": 220},
                  "incidents": {"count": 8, "severity": 3, "status": "VERIFIED"}, "closures": []}


def recommended(body):
    return next(r for r in body["routes"] if r["recommended"])


def test_route_snaps_and_returns_geometry(client):
    status, body, _ = client.call("POST", "/api/v1/routes", {"origin": SION, "destination": KURLA, "mode": "walk"})
    assert status == 200, body
    best = recommended(body)
    assert best["lengthM"] > 1000 and best["etaMin"] > 10
    assert len(best["geometry"]) > 5 and best["segmentIds"]
    assert body["snapped"]["origin"]["distanceM"] < 400
    assert body["explanation"][-1].startswith("Lower reported disruption is not a guarantee")


def test_closing_a_road_on_the_route_reroutes(client, responder):
    """Critical acceptance test: close a segment on the preferred route -> a valid alternative avoids it."""
    req = {"origin": SION, "destination": KURLA, "mode": "drive"}
    _, before, _ = client.call("POST", "/api/v1/routes", req)
    first = recommended(before)["segmentIds"]
    target = first[len(first) // 2]
    status, _, _ = responder.call("POST", "/api/v1/closures", {"segmentId": target, "reason": "Test closure"})
    assert status == 201
    _, after, _ = client.call("POST", "/api/v1/routes", req)
    second = recommended(after)["segmentIds"]
    assert target not in second
    assert all(target not in r["segmentIds"] for r in after["routes"])
    assert recommended(after)["closuresCrossed"] == 0
    # reopening restores availability
    assert responder.call("DELETE", f"/api/v1/closures/{target}")[0] == 200


def test_scenario_closure_reroutes_without_persisting(client, fresh_env):
    req = {"origin": DADAR_EAST, "destination": KURLA, "mode": "walk"}
    _, before, _ = client.call("POST", "/api/v1/routes", req)
    ids = recommended(before)["segmentIds"]
    target = ids[len(ids) // 3]
    scenario = {**HEAVY_SCENARIO, "closures": [target]}
    status, after, _ = client.call("POST", "/api/v1/routes", {**req, "scenario": scenario})
    assert status == 200 and after["mode"] == "SIMULATED"
    assert target not in recommended(after)["segmentIds"]
    assert fresh_env.list_closures("mumbai-pilot") == []


def test_closures_require_responder(client):
    assert client.call("POST", "/api/v1/closures", {"segmentId": 1})[0] == 401
    assert client.call("GET", "/api/v1/closures")[0] == 200


def test_recommended_route_has_no_more_exposure_than_fastest(client):
    status, body, _ = client.call("POST", "/api/v1/scenarios/simulate", {
        "scenario": HEAVY_SCENARIO, "route": {"origin": DADAR_EAST, "destination": KURLA, "mode": "drive"}})
    assert status == 200
    routes = body["route"]["routes"]
    best = recommended(body["route"])
    fastest = next((r for r in routes if r["role"] == "SHORTEST"), best)
    assert best["exposure"] <= fastest["exposure"] + 1e-9
    assert best["floodBlockedSegments"] == 0


def test_astar_matches_dijkstra_cost():
    pack = get_pack()
    state = compute(pack, {"r1": 40, "r3": 80, "r24": 120, "state": "SIMULATED"}, [], set(), utcnow())
    src, _ = snap(pack, SION["lat"], SION["lon"], "walk", "o")
    dst, _ = snap(pack, KURLA["lat"], KURLA["lon"], "walk", "d")
    path = astar(pack, state, src, dst, "walk", ALPHA_RECOMMENDED, True)
    dist = {src: 0.0}
    heap = [(0.0, src)]
    while heap:
        d, n = heapq.heappop(heap)
        if d > dist.get(n, 1e18):
            continue
        for nb, sid in pack.walk_adj[n]:
            if sid in state.blocked["walk"]:
                continue
            nd = d + _edge_cost(pack, state, sid, "walk", ALPHA_RECOMMENDED, None)
            if nd < dist.get(nb, 1e18):
                dist[nb] = nd
                heapq.heappush(heap, (nd, nb))
    assert abs(path.cost - dist[dst]) < 1e-6


def test_route_outside_area_rejected(client):
    status, body, _ = client.call("POST", "/api/v1/routes", {"origin": {"lat": 18.9, "lon": 72.8}, "destination": KURLA})
    assert status == 422 and body["error"]["code"] == "OUTSIDE_COVERAGE"


def test_simulation_updates_zones_and_is_labelled(client, fresh_env):
    _, live, _ = client.call("GET", "/api/v1/zones")
    status, sim, _ = client.call("POST", "/api/v1/scenarios/simulate", {"scenario": HEAVY_SCENARIO, "sheltersFrom": SION})
    assert status == 200 and sim["mode"] == "SIMULATED"
    assert sim["rain"]["provenance"]["class"] == "SIMULATED"
    assert all(z["provenance"]["class"] == "SIMULATED" for z in sim["zones"])
    assert len(sim["simulatedIncidents"]) == 8
    assert sim["comparison"]["simulated"]["CRITICAL"] > live["summary"]["CRITICAL"]
    assert sim["shelters"]["shelters"]
    assert fresh_env.list_incidents("mumbai-pilot", "0") == []  # simulation never persists


def test_more_rain_never_lowers_any_zone(client):
    light = {"rainfall": {"intensityMmHr": 5, "accumulated24hMm": 20}}
    heavy = {"rainfall": {"intensityMmHr": 90, "accumulated24hMm": 300}}
    _, a, _ = client.call("POST", "/api/v1/scenarios/simulate", {"scenario": light})
    _, b, _ = client.call("POST", "/api/v1/scenarios/simulate", {"scenario": heavy})
    sa = {z["id"]: z["score"] for z in a["zones"]}
    assert all(z["score"] >= sa[z["id"]] for z in b["zones"])
    assert sum(z["score"] for z in b["zones"]) > sum(sa.values())


def test_shelter_ranking_responds_to_overrides(client):
    _, base, _ = client.call("POST", "/api/v1/scenarios/simulate", {"scenario": {"rainfall": {"intensityMmHr": 10, "accumulated24hMm": 30}}, "sheltersFrom": SION})
    top = base["shelters"]["shelters"][0]["id"]
    scenario = {"rainfall": {"intensityMmHr": 10, "accumulated24hMm": 30},
                "shelterOverrides": [{"id": top, "status": "FULL"}]}
    _, after, _ = client.call("POST", "/api/v1/scenarios/simulate", {"scenario": scenario, "sheltersFrom": SION})
    assert after["shelters"]["shelters"][0]["id"] != top
    assert any(e["id"] == top and e["reason"] == "FULL" for e in after["shelters"]["excluded"])


def test_scenario_validation(client):
    status, body, _ = client.call("POST", "/api/v1/scenarios/simulate", {"scenario": {"rainfall": {"intensityMmHr": 999, "accumulated24hMm": 0}, "closures": [-1]}})
    assert status == 400
    fields = {d["field"] for d in body["error"]["details"]}
    assert "scenario.rainfall.intensityMmHr" in fields and "scenario.closures" in fields
