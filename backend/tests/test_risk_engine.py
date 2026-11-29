from datetime import timedelta

from app.data.loader import get_pack
from app.risk.engine import classify, compute, rain_hazard
from app.utils.timeutil import iso, utcnow

DRY = {"r1": 0.0, "r3": 0.0, "r24": 0.0, "state": "LIVE"}
HEAVY = {"r1": 60.0, "r3": 150.0, "r24": 250.0, "state": "SIMULATED"}


def incident(zone, severity, status, minutes_ago=10, iid="i1"):
    pack = get_pack()
    z = pack.zones[zone]
    return {"id": iid, "lat": z["lat"], "lon": z["lon"], "zoneId": zone, "severity": severity, "status": status,
            "createdAt": iso(utcnow() - timedelta(minutes=minutes_ago)), "reporterKey": iid}


def test_classification_thresholds():
    assert classify(0) == "LOW" and classify(24) == "LOW"
    assert classify(25) == "MODERATE" and classify(49) == "MODERATE"
    assert classify(50) == "HIGH" and classify(74) == "HIGH"
    assert classify(75) == "CRITICAL" and classify(100) == "CRITICAL"


def test_dry_and_no_reports_is_all_low():
    state = compute(get_pack(), DRY, [], set(), utcnow())
    assert all(z["level"] == "LOW" and z["score"] == 0 for z in state.zones)


def test_rainfall_raises_risk_and_breakdown_is_additive():
    pack = get_pack()
    dry = {z["id"]: z["score"] for z in compute(pack, DRY, [], set(), utcnow()).zones}
    wet = compute(pack, HEAVY, [], set(), utcnow())
    assert all(z["score"] >= dry[z["id"]] for z in wet.zones)
    assert any(z["level"] in ("HIGH", "CRITICAL") for z in wet.zones)
    for z in wet.zones:
        if z["override"] is None:
            assert abs(sum(z["breakdown"].values()) - z["score"]) <= 1
    hist_zone = next(z for z in wet.zones if z["history"]["value"] == 1.0)
    assert hist_zone["breakdown"]["history"] > 0


def test_rain_hazard_normalisation():
    assert rain_hazard({"r1": 25, "r3": 0, "r24": 0, "state": "LIVE"}) == 0.5
    assert rain_hazard({"r1": 500, "r3": 0, "r24": 0, "state": "LIVE"}) == 1.0
    assert rain_hazard({"r1": 40, "state": "UNAVAILABLE"}) == 0.0


def test_verified_severe_report_override_and_rejected_ignored():
    pack = get_pack()
    zone = next(iter(pack.zones))
    state = compute(pack, DRY, [incident(zone, 3, "VERIFIED")], set(), utcnow())
    z = next(x for x in state.zones if x["id"] == zone)
    assert z["score"] >= 80 and z["level"] == "CRITICAL" and z["override"] == "VERIFIED_SEVERE_REPORT"
    state = compute(pack, DRY, [incident(zone, 4, "REJECTED")], set(), utcnow())
    assert next(x for x in state.zones if x["id"] == zone)["score"] == 0


def test_report_weight_decays_with_age():
    pack = get_pack()
    zone = next(iter(pack.zones))
    fresh = compute(pack, DRY, [incident(zone, 2, "UNVERIFIED", 5)], set(), utcnow())
    old = compute(pack, DRY, [incident(zone, 2, "UNVERIFIED", 600)], set(), utcnow())
    f = next(x for x in fresh.zones if x["id"] == zone)["breakdown"]["reports"]
    o = next(x for x in old.zones if x["id"] == zone)["breakdown"]["reports"]
    assert f > o > 0


def test_stale_rain_lowers_confidence():
    state = compute(get_pack(), {"r1": 10, "r3": 10, "r24": 10, "state": "STALE", "ageMin": 120}, [], set(), utcnow())
    assert all(z["confidence"]["level"] == "LOW" for z in state.zones)


def test_verified_report_blocks_nearby_road_for_driving():
    pack = get_pack()
    zone, sid = next((z, s) for z in pack.zones for s in pack.zone_segments.get(z, [])
                     if not pack.segments[s].bridge and not pack.segments[s].underpass)
    lat, lon = pack.segments[sid].geom[0]
    inc = {**incident(zone, 2, "VERIFIED"), "lat": lat, "lon": lon}
    state = compute(pack, DRY, [inc], set(), utcnow())
    assert sid in state.blocked["drive"] and sid not in state.blocked["walk"]
    assert state.seg_rho[sid] >= 0.6
