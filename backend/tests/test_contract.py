"""Contract test: real API responses must contain every required field the frontend's TypeScript types declare.

The interfaces are read straight from frontend/src/types/api.ts, so changing either side without the
other fails here instead of in the browser.
"""

import re
from pathlib import Path

import pytest

from conftest import KURLA, SION

TYPES = Path(__file__).resolve().parents[2] / "frontend" / "src" / "types" / "api.ts"


def interfaces() -> dict[str, set[str]]:
    src = TYPES.read_text(encoding="utf-8")
    found: dict[str, tuple[str | None, set[str]]] = {}
    for name, parent, body in re.findall(r"export interface (\w+)(?: extends ([\w<>, ']+))? \{\n(.*?)\n\}", src, re.S):
        required = set(re.findall(r"^  (\w+):", body, re.M))  # top-level, non-optional fields only
        base = parent.split("<")[0].strip() if parent else None
        found[name] = (base, required)

    def resolve(name: str) -> set[str]:
        base, fields = found[name]
        return fields | (resolve(base) if base in found else set())

    return {name: resolve(name) for name in found}


TS = interfaces() if TYPES.exists() else {}
pytestmark = pytest.mark.skipif(not TS, reason="frontend types not found")


def missing(obj: dict, type_name: str) -> set[str]:
    return TS[type_name] - set(obj)


def test_types_were_parsed():
    for name in ("ZonesPayload", "ZoneRisk", "Rain", "Incident", "RouteResult", "RouteOption", "ShelterResult", "Shelter", "SimulateResponse", "Meta"):
        assert TS.get(name), f"could not parse interface {name}"


def test_zones_contract(client):
    _, body, _ = client.call("GET", "/api/v1/zones")
    assert not missing(body, "ZonesPayload")
    assert not missing(body["rain"], "Rain")
    assert not missing(body["zones"][0], "ZoneRisk")


def test_meta_contract(client):
    _, body, _ = client.call("GET", "/api/v1/meta")
    assert not missing(body, "Meta")


def test_incident_contract(client):
    _, created, _ = client.call("POST", "/api/v1/incidents", {"lat": 19.04352, "lon": 72.86185, "severity": 2})
    assert not missing(created, "Incident")
    _, listing, _ = client.call("GET", "/api/v1/incidents")
    assert not missing(listing["incidents"][0], "Incident")


def test_route_contract(client):
    _, body, _ = client.call("POST", "/api/v1/routes", {"origin": SION, "destination": KURLA, "mode": "walk"})
    assert not missing(body, "RouteResult")
    for route in body["routes"]:
        assert not missing(route, "RouteOption")


def test_shelter_contract(client):
    _, body, _ = client.call("GET", "/api/v1/shelters", query={"lat": str(SION["lat"]), "lon": str(SION["lon"])})
    assert not missing(body, "ShelterResult")
    assert not missing(body["shelters"][0], "Shelter")


def test_simulate_contract(client):
    _, body, _ = client.call("POST", "/api/v1/scenarios/simulate", {
        "scenario": {"rainfall": {"intensityMmHr": 60, "accumulated24hMm": 150}, "incidents": {"count": 3, "severity": 2}},
        "route": {"origin": SION, "destination": KURLA, "mode": "drive"},
        "sheltersFrom": SION,
    })
    assert not missing(body, "SimulateResponse")
    assert not missing(body["route"], "RouteResult")
    assert not missing(body["shelters"], "ShelterResult")
