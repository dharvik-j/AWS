"""Validation of scenario-simulator requests (shared by /routes and /scenarios/simulate)."""

from __future__ import annotations

from app.api.validation import Validator
from app.data.loader import get_pack

MAX_POINTS = 30
MAX_CLOSURES = 200
MAX_SHELTER_OVERRIDES = 60


def parse_scenario(s: Validator, parent: Validator) -> dict:
    pack = get_pack()
    s.no_extra({"rainfall", "incidents", "points", "closures", "includeLive", "shelterOverrides"})
    rf = s.obj("rainfall")
    intensity = rf.number("intensityMmHr", 0, 200)
    acc = rf.number("accumulated24hMm", 0, 1000)
    inc = s.obj("incidents", required=False)
    count = inc.integer("count", 0, 40, required=False, default=0)
    severity = inc.integer("severity", 1, 4, required=False, default=2)
    status = inc.choice("status", ("VERIFIED", "UNVERIFIED"), required=False, default="VERIFIED")
    points = []
    for i, p in enumerate(s.array("points", MAX_POINTS)):
        pv = Validator(p, prefix=f"scenario.points[{i}].")
        lat, lon = pv.number("lat", -90, 90), pv.number("lon", -180, 180)
        sev = pv.integer("severity", 1, 4, required=False, default=2)
        st = pv.choice("status", ("VERIFIED", "UNVERIFIED"), required=False, default="VERIFIED")
        s.merge(pv)
        if lat is not None and lon is not None:
            points.append({"lat": lat, "lon": lon, "severity": sev, "status": st})
    closures = []
    for c in s.array("closures", MAX_CLOSURES):
        if isinstance(c, bool) or not isinstance(c, int) or not 0 <= c < len(pack.segments):
            s.add_error("closures", "must contain valid road segment ids")
            break
        closures.append(c)
    overrides = {}
    for i, o in enumerate(s.array("shelterOverrides", MAX_SHELTER_OVERRIDES)):
        ov = Validator(o, prefix=f"scenario.shelterOverrides[{i}].")
        sid = ov.text("id", 10, required=True)
        cap = ov.integer("capacity", 0, 100000, required=False)
        occ = ov.integer("occupancy", 0, 100000, required=False)
        st = ov.choice("status", ("OPEN", "FULL", "CLOSED"), required=False, default="OPEN")
        s.merge(ov)
        if sid:
            overrides[sid] = {"capacity": cap, "occupancy": occ, "status": st}
    include_live = s.boolean("includeLive", True)
    s.merge(rf, inc)
    parent.merge(s)
    return {"rainfall": {"intensityMmHr": intensity or 0.0, "accumulated24hMm": acc or 0.0},
            "incidents": {"count": count, "severity": severity, "status": status},
            "points": points, "closures": closures, "includeLive": include_live, "shelterOverrides": overrides}
