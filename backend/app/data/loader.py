"""Loads the static city pack (zones, road graph, shelters, history) once per process."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

from app.config import get_settings
from app.utils.geo import LocalProjection, haversine

WALK_SPEED_KMH = 4.5
GRID_DEG = 0.002  # ~200 m buckets for nearest-node lookup


@dataclass
class Segment:
    id: int
    u: int
    v: int
    length: float
    highway: str
    name: str
    oneway: bool
    speed_kmh: float
    underpass: bool
    bridge: bool
    geom: list[tuple[float, float]]
    zones: list[str]


@dataclass
class CityPack:
    config: dict
    zones: dict[str, dict]
    nodes: list[tuple[float, float]]
    drive_ok: list[bool]
    segments: list[Segment]
    shelters: list[dict]
    history: dict
    places: dict
    proj: LocalProjection
    # derived indexes
    drive_adj: list[list[tuple[int, int]]] = field(default_factory=list)  # node -> [(neighbour, segment id)]
    walk_adj: list[list[tuple[int, int]]] = field(default_factory=list)
    node_grid: dict[tuple[int, int], list[int]] = field(default_factory=dict)
    zone_segments: dict[str, list[int]] = field(default_factory=dict)
    seg_xy: list[list[tuple[float, float]]] = field(default_factory=list)
    max_speed_kmh: float = 30.0

    # ------------------------------------------------------------------ lookups
    def in_bbox(self, lat: float, lon: float) -> bool:
        b = self.config["bbox"]
        return b["south"] <= lat <= b["north"] and b["west"] <= lon <= b["east"]

    def nearest_node(self, lat: float, lon: float, drive_only: bool = False, max_m: float = 400.0) -> tuple[int, float] | None:
        gx, gy = int(lat / GRID_DEG), int(lon / GRID_DEG)
        best, best_d = None, float("inf")
        for ring in range(0, 3):
            for dx in range(-ring, ring + 1):
                for dy in range(-ring, ring + 1):
                    if max(abs(dx), abs(dy)) != ring:
                        continue
                    for n in self.node_grid.get((gx + dx, gy + dy), ()):
                        if drive_only and not self.drive_ok[n]:
                            continue
                        nlat, nlon = self.nodes[n]
                        d = haversine(lat, lon, nlat, nlon)
                        if d < best_d:
                            best, best_d = n, d
            if best is not None and best_d <= ring * GRID_DEG * 111_000:
                break
        if best is None or best_d > max_m:
            return None
        return best, best_d

    def zone_of(self, lat: float, lon: float) -> str | None:
        """Zone whose centre is nearest, if the point lies within ~1 hex radius of it."""
        r = self.config.get("hexRadiusM", 300.0)
        best, best_d = None, float("inf")
        for z in self.zones.values():
            if abs(z["lat"] - lat) > 0.006 or abs(z["lon"] - lon) > 0.006:
                continue
            d = haversine(lat, lon, z["lat"], z["lon"])
            if d < best_d:
                best, best_d = z["id"], d
        return best if best is not None and best_d <= r * 1.05 else None


def _build(pack_dir: Path) -> CityPack:
    def load(name):
        return json.loads((pack_dir / name).read_text(encoding="utf-8"))

    config = load("config.json")
    zones = {z["id"]: z for z in load("zones.json")}
    graph = load("graph.json")
    nodes = [(n[0], n[1]) for n in graph["nodes"]]
    drive_ok = [bool(n[2]) for n in graph["nodes"]]
    segments = [
        Segment(
            id=s["id"], u=s["u"], v=s["v"], length=s["len"], highway=s["hw"], name=s["name"],
            oneway=bool(s["oneway"]), speed_kmh=float(s["spd"]), underpass=bool(s["up"]), bridge=bool(s["br"]),
            geom=[(p[0], p[1]) for p in s["geom"]], zones=s["zones"],
        )
        for s in graph["segments"]
    ]
    center = config["center"]
    pack = CityPack(
        config=config, zones=zones, nodes=nodes, drive_ok=drive_ok, segments=segments,
        shelters=load("shelters.json"), history=load("history.json"), places=load("places.json"),
        proj=LocalProjection(center["lat"], center["lon"]),
    )
    pack.drive_adj = [[] for _ in nodes]
    pack.walk_adj = [[] for _ in nodes]
    for s in segments:
        pack.drive_adj[s.u].append((s.v, s.id))
        if not s.oneway:
            pack.drive_adj[s.v].append((s.u, s.id))
        pack.walk_adj[s.u].append((s.v, s.id))
        pack.walk_adj[s.v].append((s.u, s.id))
        for z in s.zones:
            pack.zone_segments.setdefault(z, []).append(s.id)
        pack.seg_xy.append([pack.proj.xy(lat, lon) for lat, lon in s.geom])
    for i, (lat, lon) in enumerate(nodes):
        pack.node_grid.setdefault((int(lat / GRID_DEG), int(lon / GRID_DEG)), []).append(i)
    pack.max_speed_kmh = max(s.speed_kmh for s in segments)
    return pack


@lru_cache(maxsize=1)
def get_pack() -> CityPack:
    return _build(get_settings().pack_dir)


def segment_speed_ms(seg: Segment, mode: str) -> float:
    kmh = WALK_SPEED_KMH if mode == "walk" else seg.speed_kmh
    return kmh / 3.6
