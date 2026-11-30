"""Evidence assessment for flood reports.

Every report gets two separate measures:

* hazard     - how disruptive the reported water would be (from the reported depth)
* confidence - how much the information can be trusted right now (verification,
               corroboration, freshness, location precision, detail)

Confidence is an additive score whose parts are returned with it. It is NOT a
probability that flooding exists. All constants are prototype heuristics, chosen
to be explainable, not calibrated against observed floods.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime

from app.data.loader import CityPack
from app.utils.geo import haversine, point_segment_distance
from app.utils.timeutil import parse_iso

# ---------------------------------------------------------------- freshness
HALF_LIFE_H = {"VERIFIED": 6.0, "UNVERIFIED": 3.0}   # a checked report stays relevant longer
SEVERITY_HALF_LIFE_STEP = 0.25                        # deeper water drains slower: +25 % per depth step
CORROBORATION_HALF_LIFE_STEP = 0.25                   # each corroborating reporter (max 2) +25 %
CATEGORY_HALF_LIFE = {"DRAIN_OVERFLOW": 0.75}         # overflowing drains tend to clear faster
STALE_BELOW = 0.25                                    # older than two half-lives: shown as stale
MAX_AGE_H = 24.0                                      # ignored entirely after a day

# ------------------------------------------------------------ corroboration
CORROBORATE_RADIUS_M = 150.0
CORROBORATE_WINDOW_H = 3.0
COMPATIBLE = {"WATERLOGGING", "ROAD_IMPASSABLE", "DRAIN_OVERFLOW"}

# ------------------------------------------------------------- road links
ASSOCIATE_MAX_M = 60.0       # never link a report to a road further than this
ASSOCIATE_SLACK_M = 15.0     # ... or more than this beyond the nearest road
PRECISE_M = 25.0

# --------------------------------------------------------------- confidence
VERIFIED_POINTS = 0.55
UNVERIFIED_POINTS = 0.15
CORROBORATION_POINTS = 0.12  # per distinct other reporter, up to two
FRESHNESS_POINTS = 0.10
PRECISION_POINTS = {"precise": 0.06, "approximate": 0.03, "imprecise": 0.0}
DETAIL_POINTS = 0.05

HAZARD = {1: 0.3, 2: 0.6, 3: 0.85, 4: 1.0}  # ankle, knee, waist, above waist


@dataclass
class Evidence:
    incident_id: str
    status: str
    severity: int
    hazard: float
    age_min: float
    half_life_h: float
    freshness: float
    stale: bool
    corroborating: int
    duplicates: int
    cluster: str
    snap_m: float | None
    precision: str
    segments: list[int]
    confidence: float = 0.0
    factors: list[dict] = field(default_factory=list)

    @property
    def level(self) -> str:
        return "HIGH" if self.confidence >= 0.7 else "MEDIUM" if self.confidence >= 0.4 else "LOW"

    @property
    def trust(self) -> float:
        """Weight a report gets when it influences zones and roads. Verified reports count fully."""
        return 1.0 if self.status == "VERIFIED" else 0.25 + 0.75 * self.confidence

    @property
    def influence(self) -> float:
        """How strongly this report currently pushes up the risk of the roads it is linked to."""
        return self.hazard * self.trust * self.freshness

    def to_dict(self) -> dict:
        return {
            "hazard": round(self.hazard, 2),
            "ageMin": round(self.age_min),
            "freshness": round(self.freshness, 2),
            "halfLifeH": round(self.half_life_h, 1),
            "stale": self.stale,
            "confidence": {"score": round(self.confidence, 2), "level": self.level, "factors": self.factors},
            "corroboration": {"reporters": self.corroborating, "duplicates": self.duplicates, "cluster": self.cluster},
            "location": {"snapDistanceM": None if self.snap_m is None else round(self.snap_m), "precision": self.precision},
            "segments": self.segments,
        }


def age_hours(incident: dict, now: datetime) -> float:
    return max(0.0, (now - parse_iso(incident["createdAt"])).total_seconds() / 3600.0)


def is_active(incident: dict, now: datetime) -> bool:
    return incident.get("status") != "REJECTED" and age_hours(incident, now) <= MAX_AGE_H


def _reporter(incident: dict) -> str:
    return incident.get("reporterKey") or incident["id"]


def _compatible(a: dict, b: dict) -> bool:
    ca, cb = a.get("category", "WATERLOGGING"), b.get("category", "WATERLOGGING")
    return (ca == cb or (ca in COMPATIBLE and cb in COMPATIBLE)) and abs(a["severity"] - b["severity"]) <= 1


def clusters(incidents: list[dict]) -> dict[str, list[dict]]:
    """Group reports that describe the same situation: close in space and time, compatible severity."""
    parent = {i["id"]: i["id"] for i in incidents}

    def find(x: str) -> str:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    times = {i["id"]: parse_iso(i["createdAt"]) for i in incidents}
    for n, a in enumerate(incidents):
        for b in incidents[n + 1:]:
            if abs((times[a["id"]] - times[b["id"]]).total_seconds()) > CORROBORATE_WINDOW_H * 3600:
                continue
            if not _compatible(a, b):
                continue
            if haversine(a["lat"], a["lon"], b["lat"], b["lon"]) <= CORROBORATE_RADIUS_M:
                parent[find(a["id"])] = find(b["id"])
    groups: dict[str, list[dict]] = {}
    for i in incidents:
        groups.setdefault(find(i["id"]), []).append(i)
    return groups


def associate(pack: CityPack | None, lat: float, lon: float, zone_id: str | None) -> tuple[list[int], float | None]:
    """Road segments a report plausibly describes: the nearest road, and anything nearly as close."""
    if pack is None or zone_id not in pack.zones:  # outside an operational region: no road network to link to
        return [], None
    candidates = set(pack.zone_segments.get(zone_id, []))
    for nb in pack.zones[zone_id]["neighbours"]:
        candidates.update(pack.zone_segments.get(nb, []))
    px, py = pack.proj.xy(lat, lon)
    dists = []
    for sid in candidates:
        pts = pack.seg_xy[sid]
        d = min(point_segment_distance(px, py, *pts[k], *pts[k + 1]) for k in range(len(pts) - 1))
        dists.append((d, sid))
    if not dists:
        return [], None
    nearest = min(d for d, _ in dists)
    limit = min(ASSOCIATE_MAX_M, nearest + ASSOCIATE_SLACK_M)
    return sorted(sid for d, sid in dists if d <= limit), nearest


def assess(pack: CityPack | None, incidents: list[dict], now: datetime) -> dict[str, Evidence]:
    """Assess every active report. Rejected and expired reports are left out."""
    active = [i for i in incidents if is_active(i, now)]
    result: dict[str, Evidence] = {}
    for cid, group in clusters(active).items():
        for inc in group:
            own = _reporter(inc)
            others = {_reporter(o) for o in group if o["id"] != inc["id"]}
            corroborating = len(others - {own})
            duplicates = sum(1 for o in group if o["id"] != inc["id"] and _reporter(o) == own)

            status = inc["status"]
            half_life = HALF_LIFE_H.get(status, 3.0)
            half_life *= 1 + SEVERITY_HALF_LIFE_STEP * (inc["severity"] - 1)
            half_life *= 1 + CORROBORATION_HALF_LIFE_STEP * min(corroborating, 2)
            half_life *= CATEGORY_HALF_LIFE.get(inc.get("category", ""), 1.0)
            age_h = age_hours(inc, now)
            freshness = 0.5 ** (age_h / half_life)

            segments, snap = associate(pack, inc["lat"], inc["lon"], inc.get("zoneId"))
            precision = ("precise" if snap is not None and snap <= PRECISE_M
                         else "approximate" if segments else "imprecise")

            ev = Evidence(
                incident_id=inc["id"], status=status, severity=inc["severity"], hazard=HAZARD.get(inc["severity"], 0.3),
                age_min=age_h * 60, half_life_h=half_life, freshness=freshness, stale=freshness < STALE_BELOW,
                corroborating=corroborating, duplicates=duplicates, cluster=cid, snap_m=snap, precision=precision,
                segments=segments,
            )
            _score(ev, inc)
            result[inc["id"]] = ev
    return result


def _score(ev: Evidence, inc: dict) -> None:
    factors = []
    if ev.status == "VERIFIED":
        factors.append({"factor": "Checked by a responder", "points": VERIFIED_POINTS})
    else:
        factors.append({"factor": "Public report, not yet checked", "points": UNVERIFIED_POINTS})
    if ev.corroborating:
        pts = CORROBORATION_POINTS * min(ev.corroborating, 2)
        factors.append({"factor": f"{ev.corroborating} other {'person' if ev.corroborating == 1 else 'people'} reported nearby", "points": pts})
    age = round(ev.age_min)
    when = f"{age} min ago" if age < 90 else f"{round(age / 60, 1)} h ago"
    factors.append({"factor": f"Reported {when}" + (" (stale)" if ev.stale else ""), "points": FRESHNESS_POINTS * ev.freshness})
    loc_text = {"precise": "Location is on a mapped road", "approximate": "Location is near a mapped road",
                "imprecise": "Location is not close to a mapped road"}[ev.precision]
    factors.append({"factor": loc_text, "points": PRECISION_POINTS[ev.precision]})
    if len((inc.get("description") or "").strip()) >= 10:
        factors.append({"factor": "Includes a description", "points": DETAIL_POINTS})
    ev.confidence = min(1.0, sum(f["points"] for f in factors))
    ev.factors = [{"factor": f["factor"], "points": round(f["points"], 2)} for f in factors]
