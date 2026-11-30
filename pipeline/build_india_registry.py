"""Build the national geographic registry: states/UTs, districts and cities of India.

    py pipeline/build_india_registry.py

Source: OpenStreetMap via the Overpass API (ODbL). Only names, stable identifiers,
centre points and bounding boxes are kept — no boundary polygons. India's official
boundaries are published by the Survey of India; open datasets show de facto lines,
so NIVARA uses these boxes for navigation only and never draws state or national borders.

Output: data/india/registry.json
"""

from __future__ import annotations

import json
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / "pipeline" / ".cache" / "india"
OUT = ROOT / "data" / "india" / "registry.json"
OVERPASS = "https://overpass-api.de/api/interpreter"
UA = "nivara-registry-builder/1.0 (hackathon prototype)"

AREA = 'area["ISO3166-1"="IN"][admin_level=2]->.in;'
QUERIES = {
    "states": AREA + 'rel(area.in)["admin_level"="4"]["boundary"="administrative"]["ISO3166-2"~"^IN-"];out tags bb;',
    "districts": AREA + 'rel(area.in)["admin_level"="5"]["boundary"="administrative"];out tags bb;',
    "cities": AREA + 'node(area.in)["place"="city"]["name"];out;',
    # Which state each city and district actually lies in (point-in-area on OSM state boundaries, done by Overpass).
    "city_states": AREA + 'node(area.in)["place"="city"]["name"]->.cities;foreach.cities->.c(.c is_in->.a;'
                   'area.a["admin_level"="4"]["ISO3166-2"~"^IN-"]->.st;.c convert city ::id=id(),state=st.u(t["ISO3166-2"]);out;);',
    "district_states": AREA + 'rel(area.in)["admin_level"="5"]["boundary"="administrative"]->.ds;foreach.ds->.d('
                       '(node(r.d:"admin_centre");node(r.d:"label");)->.p;.p is_in->.a;'
                       'area.a["admin_level"="4"]["ISO3166-2"~"^IN-"]->.st;.d convert district ::id=id(),state=st.u(t["ISO3166-2"]);out;);',
}


def fetch(kind: str) -> dict:
    """Three light queries instead of one heavy one, so a busy Overpass server can still answer."""
    cached = CACHE / f"{kind}.json"
    if cached.exists():
        return json.loads(cached.read_text(encoding="utf-8"))
    body = urllib.parse.urlencode({"data": "[out:json][timeout:300];" + QUERIES[kind]}).encode()
    for attempt in range(8):
        try:
            req = urllib.request.Request(OVERPASS, data=body, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=400) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            CACHE.mkdir(parents=True, exist_ok=True)
            cached.write_text(json.dumps(data), encoding="utf-8")
            return data
        except Exception as err:  # noqa: BLE001 - network retry loop
            wait = 20 * (attempt + 1)
            print(f"{kind}: overpass failed ({err}); retrying in {wait}s", flush=True)
            time.sleep(wait)
    sys.exit(f"Overpass did not answer for {kind}; try again later.")


def bbox(el: dict) -> list[float] | None:
    b = el.get("bounds")
    if not b:
        return None
    return [round(b["minlat"], 4), round(b["minlon"], 4), round(b["maxlat"], 4), round(b["maxlon"], 4)]


def centre(b: list[float]) -> list[float]:
    return [round((b[0] + b[2]) / 2, 4), round((b[1] + b[3]) / 2, 4)]


def name(tags: dict) -> str:
    return tags.get("name:en") or tags.get("name") or ""


UT_CODES = {"IN-AN", "IN-CH", "IN-DH", "IN-DL", "IN-JK", "IN-LA", "IN-LD", "IN-PY", "IN-DN", "IN-DD"}


def state_for(lat: float, lon: float, states: list[dict]) -> str | None:
    """Smallest state box containing the point. Approximate near borders, which is why boxes are only used for navigation."""
    hits = [s for s in states if s["bbox"] and s["bbox"][0] <= lat <= s["bbox"][2] and s["bbox"][1] <= lon <= s["bbox"][3]]
    best = min(hits, key=lambda s: (s["bbox"][2] - s["bbox"][0]) * (s["bbox"][3] - s["bbox"][1]), default=None)
    return best["id"] if best else None


def containing_states(kind: str) -> dict[int, str]:
    """OSM id -> state code from Overpass is_in. Empty values or several matches are left out (box fallback)."""
    out = {}
    for el in fetch(kind)["elements"]:
        st = el.get("tags", {}).get("state", "")
        if st.startswith("IN-") and ";" not in st and " " not in st:
            out[el["id"]] = st
    return out


def main() -> None:
    city_state = containing_states("city_states")
    district_state = containing_states("district_states")
    exact = {"cities": 0, "districts": 0}
    states = []
    for el in fetch("states")["elements"]:
        tags = el.get("tags", {})
        b = bbox(el)
        if not b:
            continue
        states.append({"id": tags["ISO3166-2"], "name": name(tags), "type": "UT" if tags["ISO3166-2"] in UT_CODES else "STATE",
                       "bbox": b, "centre": centre(b), "osm": f"relation/{el['id']}"})

    districts = {}
    for el in fetch("districts")["elements"]:
        tags = el.get("tags", {})
        b = bbox(el)
        if not b or not name(tags):
            continue
        c = centre(b)
        st = district_state.get(el["id"]) or state_for(c[0], c[1], states)
        exact["districts"] += el["id"] in district_state
        if not st:
            continue
        key = (st, name(tags))
        area = (b[2] - b[0]) * (b[3] - b[1])
        if key not in districts or area > districts[key][0]:
            districts[key] = (area, {"id": f"osm-r{el['id']}", "name": name(tags), "state": st, "bbox": b, "centre": c,
                                     "osm": f"relation/{el['id']}"})

    cities, seen = [], set()
    for el in fetch("cities")["elements"]:
        tags = el.get("tags", {})
        st = city_state.get(el["id"]) or state_for(el["lat"], el["lon"], states)
        exact["cities"] += el["id"] in city_state
        if not st or (name(tags), st) in seen:
            continue
        seen.add((name(tags), st))
        cities.append({"id": f"osm-n{el['id']}", "name": name(tags), "state": st,
                       "centre": [round(el["lat"], 4), round(el["lon"], 4)], "osm": f"node/{el['id']}"})

    states.sort(key=lambda s: s["name"])
    district_list = sorted((d for _, d in districts.values()), key=lambda d: (d["state"], d["name"]))
    cities.sort(key=lambda c: (c["state"], c["name"]))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({
        "builtAt": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "source": "OpenStreetMap contributors (ODbL 1.0) via Overpass API",
        "note": "Names, identifiers, centres and bounding boxes only. Cities and districts are assigned to the state whose "
                "OSM boundary contains them (city node, or the district's admin centre); the few without one fall back to the "
                "smallest state box, which can be wrong near borders. Not an official boundary dataset; boundaries are not drawn. "
                "Official boundaries: Survey of India.",
        "states": states, "districts": district_list, "cities": cities,
    }, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"states/UTs: {len(states)}  districts: {len(district_list)}  cities: {len(cities)}  -> {OUT}")
    print(f"state from boundary: {exact['cities']} cities, {exact['districts']} districts; the rest by box")


if __name__ == "__main__":
    main()
