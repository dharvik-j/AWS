"""Responder triage and situation figures, computed only from stored reports and the current risk state.

Priority (0-100) is an additive, explainable score for unverified reports:
  depth 0-35 · freshness 0-20 · corroborating reporters 0-15 · road importance 0-15 · near a shelter 0-10
It ranks what to check first; it is not a measure of how dangerous a place is.
"""

from __future__ import annotations

from datetime import datetime
from statistics import median

from app.data.loader import CityPack
from app.risk.engine import ROAD_IMPASSABLE, RiskState, summary
from app.risk.evidence import Evidence, assess, is_active
from app.services.incidents import public_view
from app.utils.geo import haversine
from app.utils.timeutil import parse_iso

ROAD_IMPORTANCE = {1: 15, 2: 15, 3: 10, 4: 6}  # by road rank: trunk/primary, secondary, tertiary; others 3
NEAR_SHELTER_M = 300.0
DEPTH = {1: "Ankle-deep", 2: "Knee-deep", 3: "Waist-deep", 4: "Above-waist"}
ROAD_RANK = {"motorway": 1, "trunk": 1, "primary": 2, "secondary": 3, "tertiary": 4}


def _age_text(minutes: float) -> str:
    return f"{round(minutes)} min ago" if minutes < 90 else f"{round(minutes / 60, 1)} h ago"


def _main_road(pack: CityPack, segments: list[int]) -> tuple[str, int] | None:
    best = None
    for sid in segments:
        seg = pack.segments[sid]
        rank = ROAD_RANK.get(seg.highway.replace("_link", ""), 5)
        if best is None or rank < best[1]:
            best = (seg.name or f"an unnamed {seg.highway.replace('_', ' ')}", rank)
    return best


def priority(pack: CityPack, inc: dict, ev: Evidence) -> dict:
    parts = {
        "depth": round(35 * inc["severity"] / 4, 1),
        "freshness": round(20 * ev.freshness, 1),
        "corroboration": round(15 * min(1.0, ev.corroborating / 2), 1),
        "road": 0.0,
        "shelter": 0.0,
    }
    road = _main_road(pack, ev.segments)
    if road:
        parts["road"] = float(ROAD_IMPORTANCE.get(road[1], 3))
    nearest_shelter = min(pack.shelters, key=lambda s: haversine(inc["lat"], inc["lon"], s["lat"], s["lon"]), default=None)
    near = nearest_shelter and haversine(inc["lat"], inc["lon"], nearest_shelter["lat"], nearest_shelter["lon"]) <= NEAR_SHELTER_M
    if near:
        parts["shelter"] = 10.0
    score = round(sum(parts.values()))
    band = "HIGH" if score >= 60 else "MEDIUM" if score >= 35 else "LOW"

    clauses = [f"{DEPTH.get(inc['severity'], 'Water')} water reported {_age_text(ev.age_min)}"]
    if road:
        kind = "a major road" if road[1] <= 3 else "a local road"
        clauses.append(f"on {road[0]} ({kind})")
    else:
        clauses.append("not close to a mapped road")
    detail = []
    if ev.corroborating:
        detail.append(f"{ev.corroborating} corroborating {'report' if ev.corroborating == 1 else 'reports'} from other people")
    if ev.duplicates:
        detail.append(f"{ev.duplicates} repeat {'submission' if ev.duplicates == 1 else 'submissions'} from the same person (not counted)")
    if near:
        detail.append(f"{round(haversine(inc['lat'], inc['lon'], nearest_shelter['lat'], nearest_shelter['lon']))} m from a candidate shelter")
    if ev.stale:
        detail.append("report is now stale")
    reason = f"{band.title()} priority: " + " ".join(clauses) + ("; " + ", ".join(detail) if detail else "") + "."
    return {"score": score, "band": band, "parts": parts, "reason": reason}


def queue(pack: CityPack, incidents: list[dict], now: datetime) -> dict:
    evidence = assess(pack, incidents, now)
    pending, stale, verified, rejected = [], [], [], []
    for inc in sorted(incidents, key=lambda i: i["id"], reverse=True):
        ev = evidence.get(inc["id"])
        item = {"incident": public_view(inc), "evidence": ev.to_dict() if ev else None,
                "priority": priority(pack, inc, ev) if ev and inc["status"] == "UNVERIFIED" else None}
        if inc["status"] == "REJECTED":
            rejected.append(item)
        elif inc["status"] == "VERIFIED":
            verified.append(item)
        elif ev is None or ev.stale:
            stale.append(item)
        else:
            pending.append(item)
    pending.sort(key=lambda it: -it["priority"]["score"])
    return {"pending": pending, "stale": stale, "verified": verified, "rejected": rejected}


def insights(pack: CityPack, incidents: list[dict], state: RiskState, now: datetime) -> dict:
    """Situation and information-quality figures. Demo-seed reports are counted separately."""
    real = [i for i in incidents if i.get("source") != "DEMO_SEED"]
    evidence = state.evidence
    active_real = [i for i in real if is_active(i, now)]

    def created(i: dict) -> datetime:
        return parse_iso(i["createdAt"])

    turnaround = [(parse_iso(i["reviewedAt"]) - created(i)).total_seconds() / 60
                  for i in real if i.get("reviewedAt") and i["status"] in ("VERIFIED", "REJECTED")]
    precise = [i for i in active_real if i["id"] in evidence and evidence[i["id"]].precision != "imprecise"]
    # road figures follow the same rule as report figures: real reports only, demo data excluded
    real_roads = {sid for i in active_real for sid in evidence[i["id"]].segments}
    real_verified_roads = {sid for i in active_real if i["status"] == "VERIFIED" for sid in evidence[i["id"]].segments}
    zone_counts = summary(state.zones)
    shelters = pack.shelters
    return {
        "generatedAt": now.isoformat(timespec="seconds"),
        "reports": {
            "last48h": len(real),
            "lastHour": sum(1 for i in real if (now - created(i)).total_seconds() <= 3600),
            "awaitingCheck": sum(1 for i in active_real if i["status"] == "UNVERIFIED" and not evidence[i["id"]].stale),
            "verified": sum(1 for i in real if i["status"] == "VERIFIED"),
            "rejected": sum(1 for i in real if i["status"] == "REJECTED"),
            "stale": sum(1 for i in real if i["status"] == "UNVERIFIED" and (i["id"] not in evidence or evidence[i["id"]].stale)),
            "corroborated": sum(1 for i in active_real if evidence[i["id"]].corroborating > 0),
            "usableLocationPct": round(100 * len(precise) / len(active_real)) if active_real else None,
            "demoReports": len(incidents) - len(real),
        },
        "operations": {
            "reviewed": len(turnaround),
            "medianMinutesToReview": round(median(turnaround), 1) if turnaround else None,
        },
        "roads": {
            "closed": len(state.closures),
            "withReports": len(real_roads),
            "confirmedDeepWater": sum(1 for sid in real_verified_roads if state.condition[sid] == ROAD_IMPASSABLE),
        },
        "zones": zone_counts,
        "shelters": {
            "candidates": len(shelters),
            "verified": sum(1 for s in shelters if s.get("verification") == "VERIFIED"),
            "knownCapacity": sum(1 for s in shelters if s.get("capacity") is not None),
        },
        "rain": {"state": state.rain.get("state"), "ageMin": state.rain.get("ageMin")},
    }
