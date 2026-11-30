"""India-wide registry, region isolation and regional routing."""

import pytest
from conftest import KURLA

from app.config import get_settings
from app.data import india
from app.data.loader import get_pack, region_configs
from app.services import weather

REGIONS = ["mumbai-pilot", "chennai-south", "bengaluru-southeast"]
HYDERABAD = {"lat": 17.385, "lon": 78.4867}   # registered city, no operational region
LONDON = {"lat": 51.5072, "lon": -0.1276}

pytestmark = pytest.mark.skipif(not all(r in region_configs() for r in REGIONS) or not india.registry()["states"],
                                reason="regional packs or national registry not built")


def two_road_points(region: str):
    """Two far-apart drivable nodes of a region, as API locations."""
    pack = get_pack(region)
    nodes = [i for i, ok in enumerate(pack.drive_ok) if ok]
    a, b = pack.nodes[nodes[len(nodes) // 5]], pack.nodes[nodes[4 * len(nodes) // 5]]
    return {"lat": a[0], "lon": a[1]}, {"lat": b[0], "lon": b[1]}


def report_at(client, point, severity=2):
    return client.call("POST", "/api/v1/incidents", {**point, "severity": severity, "description": "Water on the road here"})


# ---------------------------------------------------------------- geography

def test_every_state_and_ut_is_registered(client):
    _, body, _ = client.call("GET", "/api/v1/states")
    codes = {s["id"] for s in body["states"]}
    assert len(codes) >= 36
    for code in ("IN-MH", "IN-TN", "IN-KA", "IN-TS", "IN-DL", "IN-WB", "IN-KL", "IN-GJ", "IN-RJ", "IN-LA", "IN-AN"):
        assert code in codes, code
    tn = next(s for s in body["states"] if s["id"] == "IN-TN")
    assert tn["operationalRegions"] == 1 and len(tn["bbox"]) == 4
    _, d, _ = client.call("GET", "/api/v1/districts", query={"state": "IN-TN"})
    assert d["districts"] and all(x["state"] == "IN-TN" for x in d["districts"])


@pytest.mark.parametrize("query,expected_state", [
    ("Chennai", "Tamil Nadu"), ("Hyderabad", "Telangana"), ("Kolkata", "West Bengal"), ("Jaipur", "Rajasthan"),
    ("Kochi", "Kerala"), ("Ahmedabad", "Gujarat"), ("Pune", "Maharashtra"), ("Coimbatore", "Tamil Nadu"),
])
def test_location_search_is_disambiguated_by_state(client, query, expected_state):
    _, body, _ = client.call("GET", "/api/v1/locations/search", query={"q": query})
    assert any(r["name"].lower().startswith(query.lower()) and (r["state"] == expected_state or r["kind"] == "region")
               for r in body["results"]), body["results"][:3]


def test_operational_region_is_ranked_first(client):
    _, body, _ = client.call("GET", "/api/v1/locations/search", query={"q": "Chennai"})
    assert body["results"][0]["kind"] == "region" and body["results"][0]["id"] == "chennai-south"


def test_coordinates_are_validated_against_india(client):
    status, body, _ = report_at(client, LONDON)
    assert status == 422 and body["error"]["code"] == "OUTSIDE_INDIA"
    assert client.call("GET", "/api/v1/weather", query={"lat": "51.5", "lon": "-0.12"})[0] == 422


# ------------------------------------------------------------------ coverage

def test_coverage_classes_are_honest(client):
    _, body, _ = client.call("GET", "/api/v1/coverage")
    classes = {r["id"]: r["coverage"] for r in body["operational"]["regions"]}
    assert classes["mumbai-pilot"] == "FULL"
    assert classes["chennai-south"] == "PARTIAL" and classes["bengaluru-southeast"] == "PARTIAL"
    chennai = next(r for r in body["operational"]["regions"] if r["id"] == "chennai-south")
    assert "cited past-flooding locations" in chennai["missing"] and chennai["lastUpdated"]
    assert body["geographic"]["statesAndUTs"] >= 36
    _, here, _ = client.call("GET", "/api/v1/locations/resolve", query={"lat": str(HYDERABAD["lat"]), "lon": str(HYDERABAD["lon"])})
    assert here["coverage"] == "BASE_MAP_ONLY" and here["layers"]["roads"]["available"] is False
    assert "Hyderabad" in here["name"]


# ----------------------------------------------------------------- isolation

def test_reports_stay_in_their_own_region(client):
    mumbai_point, _ = two_road_points("mumbai-pilot")
    chennai_point, _ = two_road_points("chennai-south")
    _, m, _ = report_at(client, mumbai_point)
    client.ip = "203.0.113.50"
    _, c, _ = report_at(client, chennai_point)
    assert m["regionId"] == "mumbai-pilot" and c["regionId"] == "chennai-south"
    _, chennai_feed, _ = client.call("GET", "/api/v1/regions/chennai-south/incidents")
    _, mumbai_feed, _ = client.call("GET", "/api/v1/regions/mumbai-pilot/incidents")
    assert [i["id"] for i in chennai_feed["incidents"]] == [c["id"]]
    assert m["id"] in [i["id"] for i in mumbai_feed["incidents"]] and c["id"] not in [i["id"] for i in mumbai_feed["incidents"]]
    _, bengaluru, _ = client.call("GET", "/api/v1/regions/bengaluru-southeast/zones")
    assert all(z["incidents"]["unverified"] == 0 for z in bengaluru["zones"])
    assert all(z["regionId"] == "bengaluru-southeast" for z in bengaluru["zones"])


def test_report_outside_operational_regions_goes_to_its_city(client):
    status, body, _ = report_at(client, HYDERABAD)
    assert status == 201 and body["regionId"].startswith("city:") and "Hyderabad" in body["place"]
    assert "can't affect routes" in body["message"]
    _, feed, _ = client.call("GET", f"/api/v1/regions/{body['regionId']}/incidents")
    assert [i["id"] for i in feed["incidents"]] == [body["id"]] and feed["incidents"][0]["evidence"]["segments"] == []
    _, mumbai_feed, _ = client.call("GET", "/api/v1/incidents")
    assert body["id"] not in [i["id"] for i in mumbai_feed["incidents"]]


def test_closures_and_shelters_are_regional(client, responder):
    status, _, _ = responder.call("POST", "/api/v1/closures", {"segmentId": 5, "reason": "Test", "region": "chennai-south"})
    assert status == 201
    assert [c["segmentId"] for c in client.call("GET", "/api/v1/closures", query={"region": "chennai-south"})[1]["closures"]] == [5]
    assert client.call("GET", "/api/v1/closures")[1]["closures"] == []  # Mumbai unaffected
    for region in REGIONS:
        b = region_configs()[region]["bbox"]
        _, body, _ = client.call("GET", f"/api/v1/regions/{region}/shelters")
        m = 0.005  # a building straddling the box edge has its centre up to a few hundred metres outside
        assert body["shelters"] and all(b["south"] - m <= s["lat"] <= b["north"] + m and b["west"] - m <= s["lon"] <= b["east"] + m
                                        for s in body["shelters"])


# ------------------------------------------------------------------- routing

@pytest.mark.parametrize("region", REGIONS)
def test_local_route_uses_the_regions_own_graph(client, region):
    origin, destination = two_road_points(region)
    status, body, _ = client.call("POST", "/api/v1/routes", {"origin": origin, "destination": destination, "mode": "drive", "region": region})
    assert status == 200 and body["region"] == region
    pack = get_pack(region)
    best = next(r for r in body["routes"] if r["recommended"])
    assert all(0 <= s < len(pack.segments) for s in best["segmentIds"])
    assert abs(sum(pack.segments[s].length for s in best["segmentIds"]) - best["lengthM"]) <= 1
    b = region_configs()[region]["bbox"]
    assert all(b["south"] - 0.01 <= lat <= b["north"] + 0.01 and b["west"] - 0.01 <= lon <= b["east"] + 0.01 for lat, lon in best["geometry"])


def test_closed_road_is_avoided_in_another_city(client, responder):
    origin, destination = two_road_points("chennai-south")
    req = {"origin": origin, "destination": destination, "mode": "drive", "region": "chennai-south"}
    _, before, _ = client.call("POST", "/api/v1/routes", req)
    ids = next(r for r in before["routes"] if r["recommended"])["segmentIds"]
    target = ids[len(ids) // 2]
    responder.call("POST", "/api/v1/closures", {"segmentId": target, "region": "chennai-south"})
    _, after, _ = client.call("POST", "/api/v1/routes", req)
    assert all(target not in r["segmentIds"] for r in after["routes"])


def test_unsupported_routes_are_refused_not_invented(client):
    _, chennai_b = two_road_points("chennai-south")
    status, body, _ = client.call("POST", "/api/v1/routes", {"origin": KURLA, "destination": chennai_b, "region": "mumbai-pilot"})
    assert status == 422 and body["error"]["code"] == "CROSS_REGION"
    status, body, _ = client.call("POST", "/api/v1/routes", {"origin": HYDERABAD, "destination": {"lat": 17.44, "lon": 78.50}, "region": "mumbai-pilot"})
    assert status == 422 and body["error"]["code"] == "NO_ROAD_NETWORK"
    a, b = two_road_points("chennai-south")
    status, body, _ = client.call("POST", "/api/v1/routes", {"origin": a, "destination": b, "region": "bengaluru-southeast"})
    assert status == 422 and body["error"]["code"] == "WRONG_REGION"
    status, body, _ = client.call("POST", "/api/v1/routes", {"origin": a, "destination": b, "region": "city:nowhere"})
    assert status == 404 and body["error"]["code"] == "REGION_NOT_OPERATIONAL"


# ------------------------------------------------------------------- weather

def test_weather_uses_the_selected_coordinates(client, monkeypatch):
    get_settings().weather_enabled = True
    calls = []

    def fake(lat, lon):
        calls.append((round(lat, 2), round(lon, 2)))
        return {"r1": 1.0, "r3": 2.0, "r24": 3.0, "observedAt": None, "fetchedAt": "2026-11-30T10:00:00Z", "source": weather.SOURCE}

    monkeypatch.setattr(weather, "_fetch", fake)
    client.call("GET", "/api/v1/weather", query={"lat": "13.08", "lon": "80.27"})
    client.call("GET", "/api/v1/regions/bengaluru-southeast/zones")
    centre = region_configs()["bengaluru-southeast"]["center"]
    assert (13.08, 80.27) in calls and (round(centre["lat"], 2), round(centre["lon"], 2)) in calls


def test_demo_data_exists_only_for_mumbai(responder):
    status, body, _ = responder.call("POST", "/api/v1/demo/reset")
    assert status == 200
    status, body, _ = responder.call("POST", "/api/v1/demo/reset", None, {"region": "chennai-south"})
    assert status == 400 and body["error"]["code"] == "NO_DEMO_DATA"
