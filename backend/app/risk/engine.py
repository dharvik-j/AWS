"""Explainable flood-disruption index (0-100) per zone, plus per-road-segment risk.

This is a transparent, rule-based prototype index. Weights are expert heuristics
(version WEIGHTS_VERSION) and are NOT calibrated against observed outcomes; the
output is a disruption index, not a probability of flooding.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import datetime

from app.data.loader import CityPack
from app.risk.evidence import Evidence, assess

WEIGHTS_VERSION = "weights_v2"

# rain normalisation anchors
DRAIN_DESIGN_MM_HR = 50.0      # storm-drain design intensity publicly reported for Mumbai (see docs)
R3_ANCHOR_MM = 150.0       # three hours at drain design intensity
EXTREME_24H_MM = 204.5         # IMD "extremely heavy" 24-hour threshold

POINTS = {"rain": 35.0, "terrain": 15.0, "history": 15.0, "reports": 35.0}
RAIN_BASE_SHARE = 0.4  # rain points = 35 * R * (0.4 + 0.6 * S): rain hurts low-lying zones most
NEIGHBOUR_WEIGHT = 0.4


def _count(n: int, noun: str) -> str:
    return f"{n} {noun}" + ("" if n == 1 else "s")


def classify(score: float) -> str:
    if score >= 75:
        return "CRITICAL"
    if score >= 50:
        return "HIGH"
    if score >= 25:
        return "MODERATE"
    return "LOW"


def clamp01(v: float) -> float:
    return max(0.0, min(1.0, v))


@dataclass
class RiskState:
    """Everything the router and shelter ranker need from one risk computation."""
    zones: list[dict]
    zone_score: dict[str, float]
    seg_rho: list[float]
    blocked: dict[str, set[int]]  # mode -> blocked segment ids
    closures: set[int]
    rain_r: float
    rain: dict
    incidents: list[dict]
    mode: str  # LIVE | SIMULATED
    evidence: dict[str, Evidence] = field(default_factory=dict)
    condition: list[int] = field(default_factory=list)  # per segment, ROAD_* code
    road_reports: dict[int, list[str]] = field(default_factory=dict)  # segment -> linked report ids


def rain_hazard(rain: dict) -> float:
    if rain.get("state") == "UNAVAILABLE":
        return 0.0
    if rain.get("state") == "STALE" and (rain.get("ageMin") or 0) > 360:
        return 0.0
    r1, r3, r24 = rain.get("r1") or 0.0, rain.get("r3") or 0.0, rain.get("r24") or 0.0
    return clamp01(max(r1 / DRAIN_DESIGN_MM_HR, r3 / R3_ANCHOR_MM, r24 / EXTREME_24H_MM))


# Road conditions, from strongest to weakest evidence. The map and route explanations use these codes.
ROAD_NO_REPORTS, ROAD_UNVERIFIED, ROAD_VERIFIED, ROAD_IMPASSABLE, ROAD_CLOSED = 0, 1, 2, 3, 4
ROAD_CONDITION_NAMES = {
    ROAD_NO_REPORTS: "NO_REPORTS", ROAD_UNVERIFIED: "UNVERIFIED_REPORT", ROAD_VERIFIED: "VERIFIED_REPORT",
    ROAD_IMPASSABLE: "CONFIRMED_DEEP_WATER", ROAD_CLOSED: "CLOSED",
}


def compute(pack: CityPack, rain: dict, incidents: list[dict], closures: set[int], now: datetime, mode: str = "LIVE") -> RiskState:
    R = rain_hazard(rain)
    gate = min(1.0, R / 0.3) if R > 0 else 0.0
    rain_fresh = rain.get("state") in ("LIVE", "SIMULATED")

    evidence = assess(pack, incidents, now)
    active = [i for i in incidents if i["id"] in evidence]

    # ---- community evidence per zone: each report weighted by its trust and freshness
    weight: dict[str, float] = {}
    stats: dict[str, dict] = {zid: {"verified": 0, "unverified": 0, "maxVerifiedSev": 0, "corroborated": False, "near": 0}
                              for zid in pack.zones}
    for inc in active:
        zid = inc.get("zoneId")
        if zid not in pack.zones:
            continue
        ev = evidence[inc["id"]]
        w = ev.trust * (inc["severity"] / 4.0) * ev.freshness
        weight[zid] = weight.get(zid, 0.0) + w
        st = stats[zid]
        if inc["status"] == "VERIFIED":
            st["verified"] += 1
            if ev.age_min <= 360 and not ev.stale:
                st["maxVerifiedSev"] = max(st["maxVerifiedSev"], inc["severity"])
        else:
            st["unverified"] += 1
            if ev.corroborating >= 2 and inc["severity"] >= 2 and ev.age_min <= 120:
                st["corroborated"] = True
        for nb in pack.zones[zid]["neighbours"]:
            weight[nb] = weight.get(nb, 0.0) + w * NEIGHBOUR_WEIGHT
            stats[nb]["near"] += 1

    zones_out, zone_score = [], {}
    for zid, z in pack.zones.items():
        S, H = z["susceptibility"], z["history"]
        C = 1.0 - math.exp(-weight.get(zid, 0.0))
        pts = {
            "rain": round(POINTS["rain"] * R * (RAIN_BASE_SHARE + (1 - RAIN_BASE_SHARE) * S), 1),
            "terrain": round(POINTS["terrain"] * S * gate, 1),
            "history": round(POINTS["history"] * H * gate, 1),
            "reports": round(POINTS["reports"] * C, 1),
        }
        score = min(100.0, sum(pts.values()))
        st = stats[zid]
        override = None
        if st["maxVerifiedSev"] >= 3 and score < 80:
            score, override = 80.0, "VERIFIED_SEVERE_REPORT"
        elif st["maxVerifiedSev"] == 2 and score < 60:
            score, override = 60.0, "VERIFIED_KNEE_DEEP_REPORT"
        elif st["corroborated"] and score < 55:
            score, override = 55.0, "CORROBORATED_COMMUNITY_REPORTS"
        score = round(score)

        reasons = []
        if rain_fresh:
            reasons.append("rainfall data is current" if rain.get("state") == "LIVE" else "rainfall is simulated")
        else:
            reasons.append("rainfall data is stale or unavailable")
        if st["verified"]:
            reasons.append(_count(st["verified"], "verified report") + " in this zone")
        if st["unverified"]:
            reasons.append(_count(st["unverified"], "unverified report") + " in this zone")
        single_unverified = st["unverified"] == 1 and st["verified"] == 0 and pts["reports"] > score / 2
        if not rain_fresh or single_unverified:
            level = "LOW"
        elif st["verified"] or (st["unverified"] + st["near"]) >= 2:
            level = "HIGH"
        else:
            level = "MEDIUM"
            reasons.append("no reports from people yet, so this is based on rain and terrain only")

        zone_score[zid] = score
        zones_out.append({
            "id": zid,
            "name": z["name"],
            "score": score,
            "level": classify(score),
            "breakdown": pts,
            "factorGroups": {
                "environmental": pts["rain"],
                "susceptibility": round(pts["terrain"] + pts["history"], 1),
                "reported": pts["reports"],
            },
            "override": override,
            "confidence": {"level": level, "reasons": reasons},
            "incidents": {"verified": st["verified"], "unverified": st["unverified"]},
            "terrain": {
                "elevMeanM": z["elevMeanM"], "relativeElevationM": z["tpiM"], "waterDistM": z["waterDistM"],
                "susceptibility": S, "factors": z["factors"],
            },
            "history": {"value": H, "spots": z["historySpots"]},
        })

    seg_rho, blocked, condition, road_reports = _segment_risk(pack, zone_score, R, active, evidence, closures)
    return RiskState(zones=zones_out, zone_score=zone_score, seg_rho=seg_rho, blocked=blocked,
                     closures=set(closures), rain_r=R, rain=rain, incidents=active, mode=mode,
                     evidence=evidence, condition=condition, road_reports=road_reports)


def _segment_risk(pack: CityPack, zone_score: dict[str, float], R: float, incidents: list[dict],
                  evidence: dict[str, Evidence], closures: set[int]):
    """Per-segment risk (0-1), blocked segments per travel mode, road condition and linked reports.

    A report only affects the roads it is linked to (see evidence.associate). Its influence is
    hazard x trust x freshness, so an unverified report adds a proportional penalty; only a fresh,
    verified report of knee-deep (driving) or waist-deep (walking) water blocks a road.
    """
    rho = [0.0] * len(pack.segments)
    for s in pack.segments:
        rho[s.id] = max((zone_score.get(z, 0.0) for z in s.zones), default=0.0) / 100.0

    condition = [ROAD_NO_REPORTS] * len(pack.segments)
    road_reports: dict[int, list[str]] = {}
    blocked = {"drive": set(closures), "walk": set(closures)}
    for inc in incidents:
        ev = evidence[inc["id"]]
        verified_fresh = inc["status"] == "VERIFIED" and not ev.stale
        for sid in ev.segments:
            road_reports.setdefault(sid, []).append(inc["id"])
            rho[sid] = max(rho[sid], ev.influence)
            condition[sid] = max(condition[sid], ROAD_VERIFIED if inc["status"] == "VERIFIED" else ROAD_UNVERIFIED)
            if verified_fresh and inc["severity"] >= 2:
                blocked["drive"].add(sid)
                condition[sid] = max(condition[sid], ROAD_IMPASSABLE)
            if verified_fresh and inc["severity"] >= 3:
                blocked["walk"].add(sid)

    for sid in closures:
        condition[sid] = ROAD_CLOSED
    for s in pack.segments:
        if s.underpass:
            rho[s.id] = min(1.0, rho[s.id] + 0.25 * R)
        if s.bridge:
            rho[s.id] *= 0.3
    return rho, blocked, condition, road_reports


def summary(zones: list[dict]) -> dict:
    out = {"CRITICAL": 0, "HIGH": 0, "MODERATE": 0, "LOW": 0}
    for z in zones:
        out[z["level"]] += 1
    return out
