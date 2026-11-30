"""National geographic registry: states/UTs, districts and cities of India, and location search.

Built by pipeline/build_india_registry.py from OpenStreetMap (names, ids, centres and boxes only —
no boundary polygons; official boundaries come from the Survey of India).
"""

from __future__ import annotations

import json
from functools import lru_cache

from app.config import get_settings
from app.data.loader import region_configs
from app.utils.geo import haversine

# Coordinate validation box for India (mainland, islands included). Generous on purpose;
# it decides "is this in India at all", not which state a point is in.
INDIA_BBOX = {"south": 6.4, "west": 68.0, "north": 37.6, "east": 97.5}
NEAREST_CITY_KM = 40.0


def in_india(lat: float, lon: float) -> bool:
    b = INDIA_BBOX
    return b["south"] <= lat <= b["north"] and b["west"] <= lon <= b["east"]


@lru_cache(maxsize=1)
def registry() -> dict:
    path = get_settings().data_root / "india" / "registry.json"
    if not path.exists():
        return {"states": [], "districts": [], "cities": [], "source": None, "builtAt": None}
    return json.loads(path.read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def _states_by_id() -> dict[str, dict]:
    return {s["id"]: s for s in registry()["states"]}


def state_name(state_id: str) -> str:
    s = _states_by_id().get(state_id)
    return s["name"] if s else state_id


def states() -> list[dict]:
    regions = region_configs()
    out = []
    for s in registry()["states"]:
        n = sum(1 for c in regions.values() if c.get("state") == s["id"])
        out.append({**s, "operationalRegions": n})
    return out


def districts(state_id: str | None = None) -> list[dict]:
    return [d for d in registry()["districts"] if state_id is None or d["state"] == state_id]


def nearest_city(lat: float, lon: float) -> dict | None:
    best, best_km = None, NEAREST_CITY_KM
    for c in registry()["cities"]:
        km = haversine(lat, lon, c["centre"][0], c["centre"][1]) / 1000
        if km < best_km:
            best, best_km = c, km
    return best


def state_for_point(lat: float, lon: float) -> dict | None:
    """Best guess without polygons: among states whose box contains the point, the state of the nearest
    registered city or district centre (those were placed by OSM boundaries); else the smallest box."""
    reg = registry()
    hits = {s["id"]: s for s in reg["states"] if s.get("bbox") and s["bbox"][0] <= lat <= s["bbox"][2] and s["bbox"][1] <= lon <= s["bbox"][3]}
    if not hits:
        return None
    places = [p for p in (*reg["cities"], *reg["districts"]) if p.get("state") in hits and p.get("centre")]
    if places:
        near = min(places, key=lambda p: haversine(lat, lon, p["centre"][0], p["centre"][1]))
        return hits[near["state"]]
    return min(hits.values(), key=lambda s: (s["bbox"][2] - s["bbox"][0]) * (s["bbox"][3] - s["bbox"][1]))


def base_region_for_point(lat: float, lon: float) -> tuple[str, str] | None:
    """Region id and label for a point outside every operational region: nearest city, else the state."""
    city = nearest_city(lat, lon)
    if city:
        return f"city:{city['id']}", f"{city['name']}, {state_name(city['state'])}"
    state = state_for_point(lat, lon)
    if state:
        return f"state:{state['id']}", state["name"]
    return None


def search(query: str, limit: int = 12) -> list[dict]:
    """Prefix-first search across operational regions, cities, districts and states, disambiguated by state."""
    q = query.strip().lower()
    if len(q) < 2:
        return []
    results = []

    def score(name: str) -> int | None:
        n = name.lower()
        if n == q:
            return 0
        if n.startswith(q):
            return 1
        if any(part.startswith(q) for part in n.replace(",", " ").split()):
            return 2
        if q in n:
            return 3
        return None

    for rid, cfg in region_configs().items():
        s = min((x for x in (score(cfg["name"]), score(cfg.get("city", ""))) if x is not None), default=None)
        if s is not None:
            b = cfg["bbox"]
            results.append((s - 1, {"kind": "region", "id": rid, "name": cfg["name"], "state": state_name(cfg.get("state", "")),
                                    "centre": [cfg["center"]["lat"], cfg["center"]["lon"]],
                                    "bbox": [b["south"], b["west"], b["north"], b["east"]], "coverage": "OPERATIONAL"}))
    for c in registry()["cities"]:
        s = score(c["name"])
        if s is not None:
            results.append((s + 0.1, {"kind": "city", "id": c["id"], "name": c["name"], "state": state_name(c["state"]),
                                      "centre": c["centre"], "bbox": None}))
    for d in registry()["districts"]:
        s = score(d["name"])
        if s is not None:
            results.append((s + 0.2, {"kind": "district", "id": d["id"], "name": d["name"], "state": state_name(d["state"]),
                                      "centre": d["centre"], "bbox": d["bbox"]}))
    for st in registry()["states"]:
        s = score(st["name"])
        if s is not None:
            results.append((s + 0.05, {"kind": "UT" if st["type"] == "UT" else "state", "id": st["id"], "name": st["name"],
                                       "state": None, "centre": st["centre"], "bbox": st["bbox"]}))
    results.sort(key=lambda r: (r[0], r[1]["name"]))
    return [r for _, r in results[:limit]]
