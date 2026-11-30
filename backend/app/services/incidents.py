"""Incident lifecycle: create (UNVERIFIED), review (VERIFIED / REJECTED), demo seeding."""

from __future__ import annotations

import secrets
import time
from datetime import timedelta

from app.services.store import get_store, region_of
from app.utils.timeutil import iso, utcnow

CATEGORIES = ("WATERLOGGING", "DRAIN_OVERFLOW", "ROAD_IMPASSABLE", "PEOPLE_STRANDED", "OTHER")
SEVERITY_LABELS = {1: "Ankle-deep", 2: "Knee-deep", 3: "Waist-deep", 4: "Above waist / vehicles stalled"}
DECISIONS = ("VERIFIED", "REJECTED")


def new_id(region: str, at_ms: int | None = None) -> str:
    """'<region>~<epoch ms><hex>': the region decides the storage partition, the rest sorts by time."""
    ms = at_ms if at_ms is not None else int(time.time() * 1000)
    return f"{region}~{ms:013d}{secrets.token_hex(3)}"


def provenance(item: dict) -> dict:
    if item.get("source") == "DEMO_SEED":
        return {"class": "SIMULATED", "source": "Demo seed data (not a real report)"}
    if item["status"] == "VERIFIED":
        return {"class": "VERIFIED", "source": "Citizen report verified by a responder"}
    if item["status"] == "REJECTED":
        return {"class": "COMMUNITY_REPORTED", "source": "Citizen report rejected by a responder"}
    return {"class": "COMMUNITY_REPORTED", "source": "Citizen report, not yet verified"}


def public_view(item: dict) -> dict:
    out = {k: v for k, v in item.items() if k not in ("reporterKey",)}
    out.setdefault("regionId", region_of(item["id"]))
    out["severityLabel"] = SEVERITY_LABELS.get(item["severity"], "")
    out["provenance"] = provenance(item)
    return out


def create(data: dict, region: str, zone_id: str | None, reporter_key: str, source: str = "COMMUNITY", created=None,
           place: str | None = None) -> dict:
    now = created or utcnow()
    item = {
        "id": new_id(region, int(now.timestamp() * 1000)),
        "regionId": region,
        "place": place,
        "lat": data["lat"], "lon": data["lon"], "zoneId": zone_id,
        "severity": data["severity"], "category": data["category"],
        "description": data.get("description") or "",
        "status": "UNVERIFIED", "source": source,
        "createdAt": iso(now), "updatedAt": iso(now),
        "reporterKey": reporter_key,
    }
    get_store().put_incident(item)
    return item


def review(incident_id: str, decision: str, note: str, reviewer: str) -> dict:
    store = get_store()
    now = iso(utcnow())
    updated = store.review_incident(incident_id, "UNVERIFIED", {
        "status": decision, "reviewedBy": reviewer, "reviewNote": note, "reviewedAt": now, "updatedAt": now,
    })
    store.put_audit(incident_id, {"at": now, "action": decision, "by": reviewer, "note": note})
    return updated


# Demo seed: clearly labelled SIMULATED, placed near publicly reported flooding spots.
DEMO_SEED = [
    (19.00702, 72.84168, 3, "VERIFIED", "WATERLOGGING", "Demo: waist-deep water at junction", 20),
    (19.02968, 72.85648, 2, "VERIFIED", "WATERLOGGING", "Demo: knee-deep water near market", 35),
    (19.04352, 72.86185, 2, "UNVERIFIED", "WATERLOGGING", "Demo: water rising near hotel", 15),
    (19.02631, 72.86671, 1, "UNVERIFIED", "DRAIN_OVERFLOW", "Demo: drain overflowing", 50),
    (19.05402, 72.87210, 2, "UNVERIFIED", "ROAD_IMPASSABLE", "Demo: two-wheelers turning back", 25),
    (19.06520, 72.87905, 1, "UNVERIFIED", "WATERLOGGING", "Demo: ankle-deep water", 70),
]


def reset_demo(region: str, zone_of, nearest_node) -> list[dict]:
    """Removes previous demo-seed incidents and inserts fresh ones. Real reports are untouched."""
    store = get_store()
    old = [i["id"] for i in store.list_incidents(region, "0") if i.get("source") == "DEMO_SEED"]
    store.delete_incidents(old)
    created = []
    now = utcnow()
    for lat, lon, sev, status, cat, desc, mins_ago in DEMO_SEED:
        node = nearest_node(lat, lon)
        if node is not None:
            lat, lon = node
        zid = zone_of(lat, lon)
        if not zid:
            continue
        item = create({"lat": lat, "lon": lon, "severity": sev, "category": cat, "description": desc},
                      region, zid, "demo", source="DEMO_SEED", created=now - timedelta(minutes=mins_ago))
        if status != "UNVERIFIED":
            item = review(item["id"], status, "Demo seed", "demo-seed")
        created.append(item)
    return created
