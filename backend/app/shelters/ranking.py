"""Explainable shelter ranking from one flood-penalised Dijkstra search.

score (0-100) = access time (0-40) + site flood exposure (0-25)
              + route exposure (0-15) + capacity (0-10, unknown = 5)
              + data confidence (verified 10, candidate 3)
              - step-free penalty (15) only when requested and known inaccessible
"""

from __future__ import annotations

from app.data.loader import CityPack
from app.risk.engine import RiskState
from app.routing.router import dijkstra_all, metrics, path_from_parents, snap

MAX_SEARCH_S = 2 * 3600
ETA_SCALE_MIN = {"walk": 30.0, "drive": 20.0}
TOP_N = 5


def rank(pack: CityPack, state: RiskState, lat: float, lon: float, mode: str, step_free: bool,
         overrides: dict[str, dict] | None = None) -> dict:
    src, _ = snap(pack, lat, lon, mode, "location")
    dist, parent = dijkstra_all(pack, state, src, mode, MAX_SEARCH_S)
    overrides = overrides or {}

    ranked, excluded = [], []
    for base in pack.shelters:
        sh = {**base, **overrides.get(base["id"], {})}
        simulated = base["id"] in overrides
        node = pack.nearest_node(sh["lat"], sh["lon"], drive_only=(mode == "drive"))
        if node is None:
            excluded.append({"id": sh["id"], "name": sh["name"], "reason": "NOT_ON_ROAD_NETWORK"})
            continue
        nid = node[0]
        if sh.get("status") == "CLOSED":
            excluded.append({"id": sh["id"], "name": sh["name"], "reason": "CLOSED"})
            continue
        cap, occ = sh.get("capacity"), sh.get("occupancy")
        free = None if cap is None else max(0, cap - (occ or 0))
        if sh.get("status") == "FULL" or free == 0:
            excluded.append({"id": sh["id"], "name": sh["name"], "reason": "FULL"})
            continue
        if nid not in dist:
            excluded.append({"id": sh["id"], "name": sh["name"], "reason": "NO_UNBLOCKED_PATH"})
            continue
        site_score = state.zone_score.get(sh["zoneId"], 0.0)
        ranked.append({"sh": sh, "node": nid, "cost": dist[nid], "site": site_score, "free": free, "simulated": simulated})

    # closest candidates by cost get full path metrics
    ranked.sort(key=lambda r: r["cost"])
    candidates = ranked[:15]
    has_safe_site = any(r["site"] < 75 for r in candidates)
    results = []
    for r in candidates:
        sh = r["sh"]
        if has_safe_site and r["site"] >= 75:
            excluded.append({"id": sh["id"], "name": sh["name"], "reason": "SITE_CRITICAL"})
            continue
        path = path_from_parents(pack, parent, src, r["node"]) if r["node"] != src else None
        m = metrics(pack, state, path, mode) if path and path.steps else {"etaMin": 0.0, "exposure": 0.0, "lengthM": 0, "highRiskM": 0}
        eta = m["etaMin"]
        access = 40.0 * max(0.0, 1.0 - eta / ETA_SCALE_MIN[mode])
        site = 25.0 * (1.0 - r["site"] / 100.0)
        route = 15.0 * (1.0 - m["exposure"])
        capacity = 5.0 if r["free"] is None else 10.0 * min(1.0, r["free"] / 50.0)
        verified = sh.get("verification") == "VERIFIED"
        confidence = 10.0 if verified else 3.0
        access_pen = -15.0 if (step_free and sh.get("accessible") is False) else 0.0
        score = round(max(0.0, access + site + route + capacity + confidence + access_pen))

        dist = f"{m['lengthM'] / 1000:.1f} km" if m["lengthM"] >= 1000 else f"{m['lengthM']} m"
        reasons = [f"{eta:.0f} min {'walk' if mode == 'walk' else 'drive'} ({dist}) avoiding flooded roads"]
        reasons.append(f"the site is in a {_level(r['site'])} zone (flood score {round(r['site'])})")
        if m["highRiskM"]:
            reasons.append(f"the way there includes {m['highRiskM']} m of high-risk road")
        reasons.append("capacity unknown" if r["free"] is None else f"{r['free']} places free (reported)")
        if step_free:
            acc = sh.get("accessible")
            reasons.append("step-free access unknown" if acc is None else ("step-free access" if acc else "not step-free"))
        reasons.append("responder-verified shelter" if verified else "candidate site from OpenStreetMap, not an official shelter")
        if not (verified and sh.get("status") == "OPEN"):
            reasons.append("not confirmed as open or accepting people")

        results.append({
            "id": sh["id"], "name": sh["name"], "type": sh["type"], "lat": sh["lat"], "lon": sh["lon"],
            "zoneId": sh["zoneId"], "score": score, "etaMin": eta, "distanceM": m["lengthM"],
            "capacity": sh.get("capacity"), "occupancy": sh.get("occupancy"), "accessible": sh.get("accessible"),
            "status": sh.get("status", "OPEN"), "verification": sh.get("verification"),
            "openConfirmed": bool(verified and sh.get("status") == "OPEN"),
            "demonstration": sh.get("demonstration", True),
            "breakdown": {"access": round(access, 1), "siteExposure": round(site, 1), "routeExposure": round(route, 1),
                          "capacity": round(capacity, 1), "dataConfidence": confidence, "accessibility": access_pen},
            "reasons": reasons,
            "provenance": {"class": "SIMULATED" if r["simulated"] else ("VERIFIED" if verified else "REFERENCE"),
                           "source": sh.get("source"), "demonstration": sh.get("demonstration", True)},
        })
    results.sort(key=lambda x: -x["score"])
    for i, item in enumerate(results[:TOP_N]):
        item["rank"] = i + 1
    return {"mode": state.mode, "travelMode": mode, "origin": {"lat": lat, "lon": lon},
            "shelters": results[:TOP_N], "excluded": excluded[:20]}


def _level(score: float) -> str:
    if score >= 75:
        return "Critical"
    if score >= 50:
        return "High"
    if score >= 25:
        return "Moderate"
    return "Low"

