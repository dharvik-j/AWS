"""Coverage intelligence: what NIVARA can and cannot do in each place.

Two different things are reported separately:
  * national geographic coverage  - every state/UT, district and city is registered: search, weather, reports
  * operational flood intelligence - only regions with a built road network and zones get scores, roads,
                                      routes, shelters and simulations

Classes (capability labels, never a statement about flood safety):
  FULL            road network, zones, cited flood history and candidate shelters
  PARTIAL         road network and zones, but some inputs missing (named in `missing`)
  BASE_MAP_ONLY   registered place: map, search, live rainfall and reports, no flood intelligence
  DEMONSTRATION   simulated data only (used inside the simulator; no region is permanently in this class)
  UNAVAILABLE     the region's data could not be loaded
"""

from __future__ import annotations

from app.data import india
from app.data.loader import UnknownRegion, get_pack, region_configs, region_for_point

WEATHER_LAYER = {"available": True, "source": "Open-Meteo forecast model, any coordinate (cached per ~11 km cell)"}


def region_summary(region_id: str) -> dict:
    cfg = region_configs().get(region_id)
    if cfg is None:
        return {"id": region_id, "coverage": "UNAVAILABLE", "missing": ["region is not registered"]}
    counts = cfg.get("counts", {})
    layers = {
        "roads": {"available": counts.get("segments", 0) > 0, "segments": counts.get("segments", 0),
                  "source": "OpenStreetMap", "snapshot": cfg.get("osmSnapshot")},
        "zones": {"available": counts.get("zones", 0) > 0, "zones": counts.get("zones", 0)},
        "weather": WEATHER_LAYER,
        "floodHistory": {"available": counts.get("historySpots", 0) > 0, "spots": counts.get("historySpots", 0)},
        "shelters": {"available": counts.get("shelters", 0) > 0, "candidates": counts.get("shelters", 0),
                     "verified": 0, "note": "Candidate sites from OpenStreetMap; none verified, capacity unknown"},
        "reports": {"available": True, "note": "Live citizen reports and responder verification"},
    }
    missing = [name for name, label in (("roads", "road network"), ("zones", "risk zones"),
                                         ("floodHistory", "cited past-flooding locations"), ("shelters", "candidate shelters"))
               if not layers[name]["available"]]
    if not layers["roads"]["available"] or not layers["zones"]["available"]:
        cls = "UNAVAILABLE"
    elif missing:
        cls = "PARTIAL"
    else:
        cls = "FULL"
    b = cfg["bbox"]
    return {
        "id": region_id, "name": cfg["name"], "city": cfg.get("city"), "district": cfg.get("district"),
        "state": cfg.get("state"), "stateName": india.state_name(cfg.get("state", "")),
        "centre": [cfg["center"]["lat"], cfg["center"]["lon"]], "bbox": [b["south"], b["west"], b["north"], b["east"]],
        "coverage": cls, "missing": [label for name, label in (("floodHistory", "cited past-flooding locations"),
                                                               ("shelters", "candidate shelters"),
                                                               ("roads", "road network"), ("zones", "risk zones"))
                                     if not layers[name]["available"]],
        "layers": layers, "lastUpdated": cfg.get("builtAt"),
    }


def national() -> dict:
    reg = india.registry()
    regions = [region_summary(rid) for rid in region_configs()]
    return {
        "geographic": {
            "statesAndUTs": len(reg["states"]), "districts": len(reg["districts"]), "cities": len(reg["cities"]),
            "source": reg.get("source"), "builtAt": reg.get("builtAt"),
            "capabilities": ["location search", "live rainfall at any coordinate", "citizen reports (recorded, no routing)"],
            "boundaries": "State and national boundaries are not drawn; official boundaries are published by the Survey of India.",
        },
        "operational": {
            "regions": regions,
            "byClass": {c: sum(1 for r in regions if r["coverage"] == c) for c in ("FULL", "PARTIAL", "UNAVAILABLE")},
        },
        "note": "Coverage labels describe what data NIVARA has, not whether any place is safe.",
    }


def at_point(lat: float, lon: float) -> dict:
    rid = region_for_point(lat, lon)
    if rid:
        try:
            get_pack(rid)
            return {"kind": "region", "regionId": rid, **region_summary(rid)}
        except UnknownRegion:
            return {"kind": "region", "regionId": rid, "coverage": "UNAVAILABLE"}
    base = india.base_region_for_point(lat, lon)
    city = india.nearest_city(lat, lon)
    state = india.state_for_point(lat, lon)
    return {
        "kind": "base",
        "regionId": base[0] if base else None,
        "name": base[1] if base else "India",
        "coverage": "BASE_MAP_ONLY",
        "city": city["name"] if city else None,
        "stateName": state["name"] if state else None,
        "layers": {"weather": WEATHER_LAYER, "reports": {"available": True, "note": "Recorded and shown; no road network to affect"},
                   "roads": {"available": False}, "zones": {"available": False}, "shelters": {"available": False},
                   "floodHistory": {"available": False}},
        "missing": ["road network", "risk zones", "candidate shelters", "cited past-flooding locations"],
    }
