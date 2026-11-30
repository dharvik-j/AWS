"""Builds the live or simulated risk state shared by zones, routes and shelters."""

from __future__ import annotations

from datetime import timedelta

from app.data.loader import CityPack, get_pack
from app.risk.engine import RiskState, compute
from app.services.store import get_store
from app.services.weather import current_rain
from app.utils.timeutil import iso, utcnow

LOOKBACK_H = 48
SIM_SOURCE = "Scenario simulator"


def since_id(hours: float) -> str:
    ms = int((utcnow() - timedelta(hours=hours)).timestamp() * 1000)
    return f"{ms:013d}"


def live_inputs(region: str):
    """Everything the engine needs for one region — that region's reports, closures and rain only."""
    pack = get_pack(region)
    store = get_store()
    rain = current_rain(store, pack.config["center"]["lat"], pack.config["center"]["lon"])
    incidents = store.list_incidents(region, since_id(LOOKBACK_H))
    closures = {int(c["segmentId"]) for c in store.list_closures(region)}
    return pack, rain, incidents, closures


def live_state(region: str) -> RiskState:
    pack, rain, incidents, closures = live_inputs(region)
    return compute(pack, rain, incidents, closures, utcnow(), mode="LIVE")


def scenario_state(region: str, scenario: dict) -> tuple[RiskState, list[dict], RiskState]:
    """Returns (simulated state, simulated incidents, live state for comparison)."""
    pack, live_rain, live_incidents, live_closures = live_inputs(region)
    now = utcnow()
    live = compute(pack, live_rain, live_incidents, live_closures, now, mode="LIVE")

    rf = scenario["rainfall"]
    r1 = rf["intensityMmHr"]
    acc = rf["accumulated24hMm"]
    r3 = min(max(acc, r1), r1 * 2.2)  # assume the storm eases slightly over 3 h
    rain = {"r1": r1, "r3": round(r3, 1), "r24": max(acc, r3), "state": "SIMULATED", "source": SIM_SOURCE,
            "observedAt": iso(now), "fetchedAt": iso(now), "ageMin": 0}

    sim_incidents = generate_incidents(pack, scenario["incidents"]["count"], scenario["incidents"]["severity"],
                                       scenario["incidents"]["status"], now)
    for i, p in enumerate(scenario.get("points", [])):
        zid = pack.zone_of(p["lat"], p["lon"])
        if zid:
            sim_incidents.append(_sim_incident(f"SIMP{i:02d}", p["lat"], p["lon"], zid, p["severity"],
                                               p.get("status", "VERIFIED"), now))

    incidents = (live_incidents if scenario["includeLive"] else []) + sim_incidents
    closures = (live_closures if scenario["includeLive"] else set()) | set(scenario["closures"])
    sim = compute(pack, rain, incidents, closures, now, mode="SIMULATED")
    return sim, sim_incidents, live


def _sim_incident(iid: str, lat: float, lon: float, zid: str, severity: int, status: str, now) -> dict:
    return {
        "id": iid, "lat": lat, "lon": lon, "zoneId": zid, "severity": severity, "status": status,
        "category": "WATERLOGGING", "description": "Simulated report", "createdAt": iso(now),
        "source": "SIMULATED", "provenance": {"class": "SIMULATED", "source": SIM_SOURCE},
    }


def generate_incidents(pack: CityPack, count: int, severity: int, status: str, now) -> list[dict]:
    """Deterministically place simulated reports on roads in the most flood-susceptible zones."""
    if count <= 0:
        return []
    ranked = sorted(pack.zones.values(), key=lambda z: (-(z["susceptibility"] + 0.5 * z["history"]), z["id"]))
    chosen: list[dict] = []
    blocked: set[str] = set()
    for z in ranked:
        if z["id"] in blocked:
            continue
        chosen.append(z)
        blocked.add(z["id"])
        blocked.update(z["neighbours"])
        if len(chosen) == count:
            break
    for z in ranked:
        if len(chosen) >= count:
            break
        if z not in chosen:
            chosen.append(z)
    out = []
    for i, z in enumerate(chosen[:count]):
        node = pack.nearest_node(z["lat"], z["lon"])
        lat, lon = pack.nodes[node[0]] if node else (z["lat"], z["lon"])
        out.append(_sim_incident(f"SIM{i:02d}", lat, lon, z["id"], severity, status, now))
    return out
