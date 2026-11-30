"""Build a NIVARA city pack (one operational region) from a region config.

Run once per region, offline:

    py pipeline/build_citypack.py --region chennai-south

Region configs live in pipeline/regions/<id>.json (name, state, district, bbox, history file).

Sources (all fetched at build time and cached under pipeline/.cache/):
  * OpenStreetMap via the Overpass API (ODbL) - roads, waterways, places,
    candidate shelters, stations and hospitals.
  * Open-Meteo Elevation API (Copernicus DEM GLO-90, CC BY 4.0 via Open-Meteo).
  * Hand-curated historical waterlogging spots with press citations
    (pipeline/history_sources.json).

Outputs go to data/citypack/<region id>/ and are consumed by the backend
(bundled into the Lambda package) and the frontend (copied into public/data).
Only the Python standard library is used.
"""

from __future__ import annotations

import json
import math
import time
import urllib.parse
import urllib.request
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
M_PER_DEG_LAT = 110_574.0

# Set per region by configure(); module-level so the geometry helpers stay simple.
REGION: dict = {}
CACHE = ROOT / "pipeline" / ".cache"
OUT = ROOT / "data" / "citypack"
PACK_ID = ""
BBOX = (0.0, 0.0, 0.0, 0.0)  # south, west, north, east
LAT0 = LON0 = 0.0
M_PER_DEG_LON = 111_320.0
HEX_R = 300.0  # metres, circumradius of a zone hexagon


def configure(region_id: str) -> None:
    global REGION, CACHE, OUT, PACK_ID, BBOX, LAT0, LON0, M_PER_DEG_LON, HEX_R
    REGION = json.loads((ROOT / "pipeline" / "regions" / f"{region_id}.json").read_text(encoding="utf-8"))
    PACK_ID = REGION["id"]
    BBOX = tuple(REGION["bbox"])
    LAT0 = (BBOX[0] + BBOX[2]) / 2
    LON0 = (BBOX[1] + BBOX[3]) / 2
    M_PER_DEG_LON = 111_320.0 * math.cos(math.radians(LAT0))
    HEX_R = float(REGION.get("hexRadiusM", 300))
    # the Mumbai pilot predates per-region caches and keeps its original cache location
    CACHE = ROOT / "pipeline" / ".cache" / ("" if PACK_ID == "mumbai-pilot" else PACK_ID)
    OUT = ROOT / "data" / "citypack" / PACK_ID

OVERPASS = "https://overpass-api.de/api/interpreter"
ELEVATION = "https://api.open-meteo.com/v1/elevation"
UA = "nivara-citypack-builder/1.0 (hackathon prototype)"

ROAD_CLASSES = (
    "motorway|trunk|primary|secondary|tertiary|unclassified|residential|living_street|"
    "motorway_link|trunk_link|primary_link|secondary_link|tertiary_link"
)
DEFAULT_SPEED_KMH = {
    "motorway": 45, "trunk": 35, "primary": 30, "secondary": 25, "tertiary": 20,
    "unclassified": 15, "residential": 15, "living_street": 10,
}
ROAD_RANK = {
    "motorway": 1, "trunk": 1, "primary": 2, "secondary": 3, "tertiary": 4,
    "unclassified": 5, "residential": 5, "living_street": 6,
}


# --------------------------------------------------------------------------- io

def fetch(url: str, data: dict | None = None, cache_name: str | None = None, retries: int = 7):
    if cache_name:
        cached = CACHE / cache_name
        if cached.exists():
            return json.loads(cached.read_text(encoding="utf-8"))
    body = urllib.parse.urlencode(data).encode() if data else None
    last_err = None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, data=body, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=180) as resp:
                payload = json.loads(resp.read().decode("utf-8"))
            if cache_name:
                CACHE.mkdir(parents=True, exist_ok=True)
                (CACHE / cache_name).write_text(json.dumps(payload), encoding="utf-8")
            return payload
        except Exception as err:  # noqa: BLE001 - network retry loop
            last_err = err
            wait = 10 * (attempt + 1)
            print(f"  fetch failed ({err}); retrying in {wait}s")
            time.sleep(wait)
    raise RuntimeError(f"giving up on {url}: {last_err}")


def overpass(query: str, cache_name: str):
    s, w, n, e = BBOX
    q = f"[out:json][timeout:170];{query.replace('BBOX', f'{s},{w},{n},{e}')}"
    print(f"overpass: {cache_name}")
    return fetch(OVERPASS, {"data": q}, cache_name)


# ---------------------------------------------------------------------- geometry

def to_xy(lat: float, lon: float) -> tuple[float, float]:
    return (lon - LON0) * M_PER_DEG_LON, (lat - LAT0) * M_PER_DEG_LAT


def to_latlon(x: float, y: float) -> tuple[float, float]:
    return LAT0 + y / M_PER_DEG_LAT, LON0 + x / M_PER_DEG_LON


def haversine(lat1, lon1, lat2, lon2) -> float:
    r = 6_371_000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def hex_of(lat: float, lon: float) -> tuple[int, int]:
    """Pointy-top axial hex coordinates for a point (cube rounding)."""
    x, y = to_xy(lat, lon)
    q = (math.sqrt(3) / 3 * x - y / 3) / HEX_R
    r = (2 / 3 * y) / HEX_R
    cx, cz = q, r
    cy = -cx - cz
    rx, ry, rz = round(cx), round(cy), round(cz)
    dx, dy, dz = abs(rx - cx), abs(ry - cy), abs(rz - cz)
    if dx > dy and dx > dz:
        rx = -ry - rz
    elif dy > dz:
        ry = -rx - rz
    else:
        rz = -rx - ry
    return int(rx), int(rz)


def hex_center(q: int, r: int) -> tuple[float, float]:
    x = HEX_R * math.sqrt(3) * (q + r / 2)
    y = HEX_R * 1.5 * r
    return to_latlon(x, y)


def hex_corners(q: int, r: int) -> list[tuple[float, float]]:
    x = HEX_R * math.sqrt(3) * (q + r / 2)
    y = HEX_R * 1.5 * r
    pts = []
    for i in range(6):
        ang = math.radians(60 * i - 30)
        pts.append(to_latlon(x + HEX_R * math.cos(ang), y + HEX_R * math.sin(ang)))
    return pts


HEX_NEIGHBOURS = [(1, 0), (1, -1), (0, -1), (-1, 0), (-1, 1), (0, 1)]


def simplify(coords: list[tuple[float, float]], tol_m: float = 4.0) -> list[tuple[float, float]]:
    """Douglas-Peucker in local metres."""
    if len(coords) < 3:
        return coords
    pts = [to_xy(lat, lon) for lat, lon in coords]
    keep = [False] * len(pts)
    keep[0] = keep[-1] = True
    stack = [(0, len(pts) - 1)]
    while stack:
        a, b = stack.pop()
        ax, ay = pts[a]
        bx, by = pts[b]
        dx, dy = bx - ax, by - ay
        norm = math.hypot(dx, dy) or 1e-9
        best, idx = 0.0, -1
        for i in range(a + 1, b):
            px, py = pts[i]
            d = abs(dy * px - dx * py + bx * ay - by * ax) / norm
            if d > best:
                best, idx = d, i
        if best > tol_m and idx > 0:
            keep[idx] = True
            stack.append((a, idx))
            stack.append((idx, b))
    return [c for c, k in zip(coords, keep) if k]


def r5(v: float) -> float:
    return round(v, 5)


def clamp01(v: float) -> float:
    return max(0.0, min(1.0, v))


# ------------------------------------------------------------------------ roads

def parse_speed(tags: dict, highway: str) -> int:
    base = highway.replace("_link", "")
    default = DEFAULT_SPEED_KMH.get(base, 15)
    raw = tags.get("maxspeed", "")
    try:
        v = int(raw.split()[0])
        return max(5, min(default + 10, v))  # congestion: never faster than class default + 10
    except (ValueError, IndexError):
        return default


def build_roads():
    data = overpass(f'way["highway"~"^({ROAD_CLASSES})$"](BBOX);out body;>;out skel qt;', "roads.json")
    coords: dict[int, tuple[float, float]] = {}
    ways = []
    for el in data["elements"]:
        if el["type"] == "node":
            coords[el["id"]] = (el["lat"], el["lon"])
        elif el["type"] == "way":
            ways.append(el)
    usage: dict[int, int] = defaultdict(int)
    for w in ways:
        for i, nid in enumerate(w["nodes"]):
            usage[nid] += 2 if i in (0, len(w["nodes"]) - 1) else 1

    segments = []
    for w in ways:
        tags = w.get("tags", {})
        hw = tags.get("highway", "residential")
        if tags.get("access") in ("private", "no"):
            continue
        oneway = tags.get("oneway", "no")
        is_oneway = oneway in ("yes", "1", "true", "-1") or tags.get("junction") == "roundabout"
        nodes = [n for n in w["nodes"] if n in coords]
        if oneway == "-1":
            nodes = list(reversed(nodes))
        if len(nodes) < 2:
            continue
        layer = 0
        try:
            layer = int(tags.get("layer", "0"))
        except ValueError:
            pass
        underpass = tags.get("tunnel") in ("yes", "building_passage", "culvert") or layer < 0
        bridge = tags.get("bridge") not in (None, "no") or layer > 0
        start = 0
        for i in range(1, len(nodes)):
            if usage[nodes[i]] >= 2 or i == len(nodes) - 1:
                part = nodes[start : i + 1]
                if len(part) >= 2 and part[0] != part[-1]:
                    pts = [coords[n] for n in part]
                    length = sum(haversine(*pts[k], *pts[k + 1]) for k in range(len(pts) - 1))
                    if length >= 1.0:
                        segments.append({
                            "u_osm": part[0], "v_osm": part[-1], "pts": pts, "length": length,
                            "highway": hw, "name": tags.get("name") or tags.get("ref") or "",
                            "oneway": is_oneway, "underpass": underpass, "bridge": bridge,
                            "speed": parse_speed(tags, hw), "way": w["id"],
                        })
                start = i
    print(f"  raw segments: {len(segments)}")

    # keep largest weakly connected component
    adj: dict[int, set[int]] = defaultdict(set)
    for s in segments:
        adj[s["u_osm"]].add(s["v_osm"])
        adj[s["v_osm"]].add(s["u_osm"])
    seen, best = set(), set()
    for start_node in adj:
        if start_node in seen:
            continue
        comp, stack = set(), [start_node]
        while stack:
            n = stack.pop()
            if n in comp:
                continue
            comp.add(n)
            stack.extend(adj[n] - comp)
        seen |= comp
        if len(comp) > len(best):
            best = comp
    segments = [s for s in segments if s["u_osm"] in best]

    # strongly connected component for driving (respecting one-way)
    out_adj: dict[int, list[int]] = defaultdict(list)
    in_adj: dict[int, list[int]] = defaultdict(list)
    for s in segments:
        out_adj[s["u_osm"]].append(s["v_osm"])
        in_adj[s["v_osm"]].append(s["u_osm"])
        if not s["oneway"]:
            out_adj[s["v_osm"]].append(s["u_osm"])
            in_adj[s["u_osm"]].append(s["v_osm"])
    drive_ok = largest_scc(best, out_adj, in_adj)

    node_ids = sorted(best)
    index = {nid: i for i, nid in enumerate(node_ids)}
    nodes = [[r5(coords[n][0]), r5(coords[n][1]), 1 if n in drive_ok else 0] for n in node_ids]
    out_segments = []
    for sid, s in enumerate(segments):
        out_segments.append({
            "id": sid,
            "u": index[s["u_osm"]],
            "v": index[s["v_osm"]],
            "len": round(s["length"], 1),
            "hw": s["highway"],
            "name": s["name"],
            "oneway": 1 if s["oneway"] else 0,
            "spd": s["speed"],
            "up": 1 if s["underpass"] else 0,
            "br": 1 if s["bridge"] else 0,
            "geom": [[r5(a), r5(b)] for a, b in simplify(s["pts"])],
            "full": s["pts"],
        })
    print(f"  graph: {len(nodes)} nodes, {len(out_segments)} segments, drive-connected nodes {len(drive_ok)}")
    return nodes, out_segments


def largest_scc(nodes, out_adj, in_adj) -> set[int]:
    # Kosaraju, iterative
    order, visited = [], set()
    for n in nodes:
        if n in visited:
            continue
        stack = [(n, iter(out_adj[n]))]
        visited.add(n)
        while stack:
            node, it = stack[-1]
            nxt = next(it, None)
            if nxt is None:
                stack.pop()
                order.append(node)
            elif nxt not in visited:
                visited.add(nxt)
                stack.append((nxt, iter(out_adj[nxt])))
    assigned, best = set(), set()
    for n in reversed(order):
        if n in assigned:
            continue
        comp, stack = set(), [n]
        while stack:
            x = stack.pop()
            if x in assigned:
                continue
            assigned.add(x)
            comp.add(x)
            stack.extend(y for y in in_adj[x] if y not in assigned)
        if len(comp) > len(best):
            best = comp
    return best


# ----------------------------------------------------------------------- others

def build_waterways():
    data = overpass('way["waterway"~"^(river|canal|stream|drain|ditch)$"](BBOX);out geom tags;', "waterways.json")
    feats, pts = [], []
    for el in data["elements"]:
        geom = el.get("geometry") or []
        line = [(g["lat"], g["lon"]) for g in geom]
        if len(line) < 2:
            continue
        pts.extend(line)
        tags = el.get("tags", {})
        feats.append({
            "type": "Feature",
            "properties": {"name": tags.get("name", ""), "kind": tags.get("waterway")},
            "geometry": {"type": "LineString", "coordinates": [[r5(lon), r5(lat)] for lat, lon in simplify(line, 6)]},
        })
    print(f"  waterways: {len(feats)}")
    return feats, pts


def build_places():
    data = overpass('node["place"~"^(suburb|neighbourhood|quarter)$"]["name"](BBOX);out;', "places.json")
    return [(el["lat"], el["lon"], el["tags"]["name"]) for el in data["elements"]]


def build_pois():
    data = overpass(
        '(nwr["amenity"~"^(school|college|community_centre|social_facility)$"]["name"](BBOX);'
        'nwr["amenity"="hospital"]["name"](BBOX);'
        'node["railway"="station"]["name"](BBOX););out center tags;',
        "pois.json",
    )
    items = []
    for el in data["elements"]:
        c = el if "lat" in el else el.get("center")
        if not c:
            continue
        t = el.get("tags", {})
        items.append({"osm": f"{el['type']}/{el['id']}", "lat": c["lat"], "lon": c["lon"], "tags": t})
    return items


def elevations(points: list[tuple[float, float]]) -> list[float]:
    out = []
    for i in range(0, len(points), 100):
        chunk = points[i : i + 100]
        lat = ",".join(f"{p[0]:.5f}" for p in chunk)
        lon = ",".join(f"{p[1]:.5f}" for p in chunk)
        url = f"{ELEVATION}?latitude={lat}&longitude={lon}"
        res = fetch(url, cache_name=f"elev_{i:05d}.json")
        out.extend(res["elevation"])
        time.sleep(0.3)
    return out


# ------------------------------------------------------------------------- main

def main():
    OUT.mkdir(parents=True, exist_ok=True)
    built_at = datetime.now(timezone.utc).isoformat(timespec="seconds")

    nodes, segments = build_roads()
    water_feats, water_pts = build_waterways()
    places = build_places()
    pois = build_pois()
    history_file = REGION.get("historyFile")
    history = (json.loads((ROOT / "pipeline" / history_file).read_text(encoding="utf-8")) if history_file
               else {"note": "No past-flooding locations have been curated for this region yet.", "spots": []})

    # ---- zones: hex cells that contain at least 3 road nodes
    counts: dict[tuple[int, int], int] = defaultdict(int)
    for lat, lon, _ in nodes:
        counts[hex_of(lat, lon)] += 1
    cells = sorted([k for k, v in counts.items() if v >= 3], key=lambda k: (-k[1], k[0]))
    cell_index = {k: i for i, k in enumerate(cells)}
    zone_id = {k: f"Z{i + 1:03d}" for i, k in enumerate(cells)}
    print(f"  zones: {len(cells)}")

    # ---- elevation samples: centre + 6 inner points per cell
    sample_pts, owners = [], []
    for k in cells:
        clat, clon = hex_center(*k)
        sample_pts.append((clat, clon))
        owners.append(k)
        for (plat, plon) in hex_corners(*k):
            sample_pts.append((clat + 0.6 * (plat - clat), clon + 0.6 * (plon - clon)))
            owners.append(k)
    elev = elevations(sample_pts)
    by_cell: dict[tuple[int, int], list[float]] = defaultdict(list)
    for k, e in zip(owners, elev):
        if e is not None:
            by_cell[k].append(float(e))

    # water distance (sampled vertices)
    water_xy = [to_xy(*p) for p in water_pts[::2]]

    def water_dist(lat, lon):
        if not water_xy:
            return 5000.0
        x, y = to_xy(lat, lon)
        return min(math.hypot(x - wx, y - wy) for wx, wy in water_xy)

    # history per cell
    hist_cells: dict[tuple[int, int], list[str]] = defaultdict(list)
    for spot in history["spots"]:
        hist_cells[hex_of(spot["lat"], spot["lon"])].append(spot["id"])

    zone_records, zone_feats = [], []
    means = {k: (sum(v) / len(v) if v else 0.0) for k, v in by_cell.items()}
    for k in cells:
        clat, clon = hex_center(*k)
        vals = by_cell.get(k) or [0.0]
        mean = sum(vals) / len(vals)
        lo, hi = min(vals), max(vals)
        nb = [means[(k[0] + dq, k[1] + dr)] for dq, dr in HEX_NEIGHBOURS if (k[0] + dq, k[1] + dr) in cell_index]
        tpi = mean - (sum(nb) / len(nb)) if nb else 0.0
        slope_deg = math.degrees(math.atan((hi - lo) / (HEX_R * 1.2)))
        dist_w = water_dist(clat, clon)
        low_rel = clamp01(-tpi / 3.0)
        low_abs = clamp01((12.0 - mean) / 12.0)
        flat = clamp01(1.0 - slope_deg / 3.0)
        near_water = clamp01(1.0 - dist_w / 600.0)
        susceptibility = round(0.45 * low_rel + 0.25 * low_abs + 0.15 * flat + 0.15 * near_water, 3)
        hist_ids = list(hist_cells.get(k, []))
        hist = 1.0 if hist_ids else 0.0
        if not hist_ids:
            for dq, dr in HEX_NEIGHBOURS:
                if hist_cells.get((k[0] + dq, k[1] + dr)):
                    hist = 0.5
                    hist_ids = list(hist_cells[(k[0] + dq, k[1] + dr)])
                    break
        name = min(places, key=lambda p: haversine(clat, clon, p[0], p[1]))[2] if places else zone_id[k]
        neighbours = [zone_id[(k[0] + dq, k[1] + dr)] for dq, dr in HEX_NEIGHBOURS if (k[0] + dq, k[1] + dr) in cell_index]
        rec = {
            "id": zone_id[k], "name": name, "q": k[0], "r": k[1],
            "lat": r5(clat), "lon": r5(clon),
            "elevMeanM": round(mean, 1), "elevMinM": round(lo, 1), "tpiM": round(tpi, 2),
            "slopeDeg": round(slope_deg, 2), "waterDistM": round(dist_w), "roadNodes": counts[k],
            "factors": {"lowRelative": round(low_rel, 3), "lowAbsolute": round(low_abs, 3),
                        "flat": round(flat, 3), "nearWater": round(near_water, 3)},
            "susceptibility": susceptibility, "history": hist, "historySpots": hist_ids,
            "neighbours": neighbours,
        }
        zone_records.append(rec)
        ring = [[r5(lon), r5(lat)] for lat, lon in hex_corners(*k)]
        ring.append(ring[0])
        zone_feats.append({"type": "Feature", "id": rec["id"],
                           "properties": {"id": rec["id"], "name": name},
                           "geometry": {"type": "Polygon", "coordinates": [ring]}})

    # ---- segments -> zones (sample every ~40 m)
    for s in segments:
        zs = []
        pts = s.pop("full")
        for a, b in zip(pts, pts[1:]):
            d = haversine(*a, *b)
            steps = max(1, int(d // 40))
            for t in range(steps + 1):
                lat = a[0] + (b[0] - a[0]) * t / steps
                lon = a[1] + (b[1] - a[1]) * t / steps
                key = hex_of(lat, lon)
                if key in zone_id and zone_id[key] not in zs:
                    zs.append(zone_id[key])
        if not zs:
            mid = pts[len(pts) // 2]
            nearest = min(zone_records, key=lambda z: haversine(mid[0], mid[1], z["lat"], z["lon"]))
            zs = [nearest["id"]]
        s["zones"] = zs

    # ---- shelters (candidates), stations, hospitals
    shelters, buckets = [], set()
    cands = [p for p in pois if p["tags"].get("amenity") in ("community_centre", "social_facility", "college", "school")]
    pref = {"community_centre": 0, "social_facility": 1, "college": 2, "school": 3}
    cands.sort(key=lambda p: (pref.get(p["tags"].get("amenity"), 9), p["osm"]))
    for p in cands:
        bucket = (int(p["lat"] / 0.0065), int(p["lon"] / 0.0065))
        if bucket in buckets:
            continue
        key = hex_of(p["lat"], p["lon"])
        if key not in zone_id:
            continue
        buckets.add(bucket)
        shelters.append({
            "id": f"SH{len(shelters) + 1:03d}",
            "name": p["tags"]["name"],
            "type": p["tags"]["amenity"],
            "lat": r5(p["lat"]), "lon": r5(p["lon"]),
            "zoneId": zone_id[key],
            "capacity": None, "occupancy": None, "accessible": None,
            "status": "OPEN",
            "verification": "UNVERIFIED_CANDIDATE",
            "demonstration": True,
            "source": f"https://www.openstreetmap.org/{p['osm']}",
        })
    stations = [{"name": p["tags"]["name"], "lat": r5(p["lat"]), "lon": r5(p["lon"]), "kind": "station"}
                for p in pois if p["tags"].get("railway") == "station"]
    hospitals = [{"name": p["tags"]["name"], "lat": r5(p["lat"]), "lon": r5(p["lon"]), "kind": "hospital"}
                 for p in pois if p["tags"].get("amenity") == "hospital"]
    print(f"  shelters: {len(shelters)}, stations: {len(stations)}, hospitals: {len(hospitals)}")

    # ---- write
    config = {
        "packId": PACK_ID,
        "name": REGION["name"],
        "city": REGION["city"],
        "district": REGION["district"],
        "state": REGION["state"],
        "bbox": {"south": BBOX[0], "west": BBOX[1], "north": BBOX[2], "east": BBOX[3]},
        "center": {"lat": round(LAT0, 5), "lon": round(LON0, 5)},
        "zoom": 14,
        "hexRadiusM": HEX_R,
        "builtAt": built_at,
        "osmSnapshot": built_at[:10],
        "counts": {"zones": len(zone_records), "nodes": len(nodes), "segments": len(segments),
                   "shelters": len(shelters), "historySpots": len(history["spots"])},
        "attribution": [
            "Road, place, waterway and facility data © OpenStreetMap contributors (ODbL 1.0)",
            "Elevation: Copernicus DEM GLO-90 via Open-Meteo Elevation API (CC BY 4.0)",
            "Rainfall: Open-Meteo Forecast API (CC BY 4.0)",
        ],
    }
    write(OUT / "config.json", config)
    write(OUT / "zones.json", zone_records)
    write(OUT / "zones.geojson", {"type": "FeatureCollection", "features": zone_feats})
    write(OUT / "graph.json", {"nodes": nodes, "segments": [{k: v for k, v in s.items() if k != "geom"} | {"geom": s["geom"]} for s in segments]})
    road_feats = [{
        "type": "Feature", "id": s["id"],
        "properties": {"id": s["id"], "name": s["name"], "hw": s["hw"], "rank": ROAD_RANK.get(s["hw"].replace("_link", ""), 5),
                       "up": s["up"], "br": s["br"], "oneway": s["oneway"]},
        "geometry": {"type": "LineString", "coordinates": [[lon, lat] for lat, lon in s["geom"]]},
    } for s in segments]
    write(OUT / "roads.geojson", {"type": "FeatureCollection", "features": road_feats})
    write(OUT / "waterways.geojson", {"type": "FeatureCollection", "features": water_feats})
    write(OUT / "shelters.json", shelters)
    write(OUT / "places.json", {"stations": stations, "hospitals": hospitals})
    write(OUT / "history.json", history)
    for f in sorted(OUT.iterdir()):
        print(f"  {f.name}: {f.stat().st_size / 1024:.0f} KB")


def write(path: Path, obj) -> None:
    path.write_text(json.dumps(obj, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


if __name__ == "__main__":
    import argparse

    ap = argparse.ArgumentParser()
    ap.add_argument("--region", required=True, help="id of a config in pipeline/regions/")
    configure(ap.parse_args().region)
    main()
