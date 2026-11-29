"""Flood-aware A* routing over the OSM road graph.

cost(edge) = base_time * (1 + alpha * rho^2) + accessibility_penalty
  * base_time = length / speed (walk 4.5 km/h, drive by road class)
  * rho       = segment flood risk 0..1 from the risk engine
  * penalty   = 60 s on underpasses while it is raining meaningfully
Closed segments are removed from the graph; verified impassable segments are
removed for the recommended route only.
"""

from __future__ import annotations

import heapq
from dataclasses import dataclass

from app.data.loader import CityPack, WALK_SPEED_KMH, segment_speed_ms
from app.risk.engine import RiskState
from app.utils.geo import haversine

ALPHA_RECOMMENDED = 4.0
UNDERPASS_PENALTY_S = 60.0
ALT_PENALTY_MULT = 1.6
ALT_MAX_OVERLAP = 0.8
HIGH_RISK_RHO = 0.5
DISCLAIMER = "Lower known flood exposure is not a guarantee of safety. Follow official instructions and call 112 in an emergency."


class RoutingError(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


@dataclass
class Path:
    steps: list[tuple[int, bool]]  # (segment id, travelled u->v)
    cost: float


def _edge_cost(pack: CityPack, state: RiskState, sid: int, mode: str, alpha: float, mult: dict[int, float] | None) -> float:
    seg = pack.segments[sid]
    t = seg.length / segment_speed_ms(seg, mode)
    if alpha > 0:
        rho = state.seg_rho[sid]
        t = t * (1.0 + alpha * rho * rho)
        if seg.underpass and state.rain_r > 0.3:
            t += UNDERPASS_PENALTY_S
    if mult and sid in mult:
        t *= mult[sid]
    return t


def _blocked_set(state: RiskState, mode: str, use_flood_blocks: bool) -> set[int]:
    return state.blocked[mode] if use_flood_blocks else state.closures


def astar(pack: CityPack, state: RiskState, src: int, dst: int, mode: str, alpha: float,
          use_flood_blocks: bool, mult: dict[int, float] | None = None) -> Path | None:
    adj = pack.walk_adj if mode == "walk" else pack.drive_adj
    blocked = _blocked_set(state, mode, use_flood_blocks)
    vmax = (WALK_SPEED_KMH if mode == "walk" else pack.max_speed_kmh) / 3.6
    dlat, dlon = pack.nodes[dst]

    def h(n: int) -> float:
        lat, lon = pack.nodes[n]
        return haversine(lat, lon, dlat, dlon) / vmax

    g = {src: 0.0}
    parent: dict[int, tuple[int, int]] = {}
    heap = [(h(src), 0.0, src)]
    closed = set()
    while heap:
        _, cost, node = heapq.heappop(heap)
        if node in closed:
            continue
        if node == dst:
            break
        closed.add(node)
        for nb, sid in adj[node]:
            if sid in blocked or nb in closed:
                continue
            nc = cost + _edge_cost(pack, state, sid, mode, alpha, mult)
            if nc < g.get(nb, float("inf")):
                g[nb] = nc
                parent[nb] = (node, sid)
                heapq.heappush(heap, (nc + h(nb), nc, nb))
    if dst not in g:
        return None
    return Path(steps=path_from_parents(pack, parent, src, dst).steps, cost=g[dst])


def dijkstra_all(pack: CityPack, state: RiskState, src: int, mode: str, max_cost: float):
    """One-to-all search with recommended-route costs; returns (cost, parent)."""
    adj = pack.walk_adj if mode == "walk" else pack.drive_adj
    blocked = _blocked_set(state, mode, True)
    dist = {src: 0.0}
    parent: dict[int, tuple[int, int]] = {}
    heap = [(0.0, src)]
    while heap:
        cost, node = heapq.heappop(heap)
        if cost > dist.get(node, float("inf")) or cost > max_cost:
            continue
        for nb, sid in adj[node]:
            if sid in blocked:
                continue
            nc = cost + _edge_cost(pack, state, sid, mode, ALPHA_RECOMMENDED, None)
            if nc < dist.get(nb, float("inf")):
                dist[nb] = nc
                parent[nb] = (node, sid)
                heapq.heappush(heap, (nc, nb))
    return dist, parent


def path_from_parents(pack: CityPack, parent: dict, src: int, dst: int) -> Path:
    steps, n = [], dst
    while n != src:
        prev, sid = parent[n]
        steps.append((sid, pack.segments[sid].u == prev))
        n = prev
    steps.reverse()
    return Path(steps=steps, cost=0.0)


def metrics(pack: CityPack, state: RiskState, path: Path, mode: str) -> dict:
    length = eta = weighted = high = 0.0
    max_rho = 0.0
    flood_blocked = closures = underpasses = 0
    geometry: list[list[float]] = []
    names: dict[str, float] = {}
    for sid, forward in path.steps:
        seg = pack.segments[sid]
        rho = state.seg_rho[sid]
        length += seg.length
        eta += seg.length / segment_speed_ms(seg, mode)
        weighted += seg.length * rho
        max_rho = max(max_rho, rho)
        if rho >= HIGH_RISK_RHO:
            high += seg.length
        if sid in state.closures:
            closures += 1
        elif sid in state.blocked[mode]:
            flood_blocked += 1
        if seg.underpass:
            underpasses += 1
        if seg.name:
            names[seg.name] = names.get(seg.name, 0.0) + seg.length
        pts = seg.geom if forward else list(reversed(seg.geom))
        start = 1 if geometry else 0
        geometry.extend([[p[0], p[1]] for p in pts[start:]])
    return {
        "lengthM": round(length),
        "etaMin": round(eta / 60.0, 1),
        "exposure": round(weighted / length, 3) if length else 0.0,
        "maxRisk": round(max_rho, 2),
        "highRiskM": round(high),
        "floodBlockedSegments": flood_blocked,
        "closuresCrossed": closures,
        "underpasses": underpasses,
        "via": [n for n, _ in sorted(names.items(), key=lambda kv: -kv[1])[:3]],
        "segmentIds": [sid for sid, _ in path.steps],
        "geometry": geometry,
    }


def snap(pack: CityPack, lat: float, lon: float, mode: str, label: str) -> tuple[int, float]:
    if not pack.in_bbox(lat, lon):
        raise RoutingError("OUTSIDE_PILOT_AREA", f"The {label} is outside the area JalRakshak covers (Dadar, Sion, Kurla and BKC).")
    found = pack.nearest_node(lat, lon, drive_only=(mode == "drive"))
    if found is None:
        raise RoutingError("OUTSIDE_NETWORK", f"The {label} is more than 400 m from any mapped road. Pick a point on or near a road.")
    return found


def plan(pack: CityPack, state: RiskState, origin: dict, destination: dict, mode: str) -> dict:
    src, src_d = snap(pack, origin["lat"], origin["lon"], mode, "start point")
    dst, dst_d = snap(pack, destination["lat"], destination["lon"], mode, "destination")
    if src == dst:
        raise RoutingError("SAME_LOCATION", "The start and destination are at the same spot on the road network.")

    fastest = astar(pack, state, src, dst, mode, alpha=0.0, use_flood_blocks=False)
    best = astar(pack, state, src, dst, mode, alpha=ALPHA_RECOMMENDED, use_flood_blocks=True)
    flags: list[str] = []
    routes: list[dict] = []

    if fastest is None and best is None:
        flags.append("NO_PATH")
        return _result(pack, src, dst, src_d, dst_d, routes, flags,
                       ["The current road closures cut these two points off from each other."], state, mode)

    fast_m = metrics(pack, state, fastest, mode) if fastest else None
    best_m = metrics(pack, state, best, mode) if best else None

    if best_m is None:
        flags.append("ALL_PATHS_BLOCKED")
        routes.append({"id": "A", "role": "FASTEST", "label": "Fastest (ignores flooding)", "recommended": False, **fast_m})
        return _result(pack, src, dst, src_d, dst_d, routes, flags, [
            "Every route we know of goes through confirmed deep water. If you can, stay where you are or check the Shelters tab.",
        ], state, mode)

    same = fastest is not None and [s for s, _ in fastest.steps] == [s for s, _ in best.steps]
    routes.append({"id": "B", "role": "RECOMMENDED", "label": "Recommended", "recommended": True, **best_m})
    if fast_m and not same:
        routes.append({"id": "A", "role": "FASTEST", "label": "Fastest (ignores flooding)", "recommended": False, **fast_m})

    mult = {sid: ALT_PENALTY_MULT for sid, _ in best.steps}
    alt = astar(pack, state, src, dst, mode, alpha=ALPHA_RECOMMENDED, use_flood_blocks=True, mult=mult)
    if alt is not None:
        best_ids = set(best_m["segmentIds"])
        alt_m = metrics(pack, state, alt, mode)
        shared = sum(pack.segments[s].length for s in alt_m["segmentIds"] if s in best_ids)
        overlap = shared / max(1.0, alt_m["lengthM"])
        dup_fast = fast_m is not None and alt_m["segmentIds"] == fast_m["segmentIds"]
        if overlap < ALT_MAX_OVERLAP and not dup_fast:
            routes.append({"id": "C", "role": "ALTERNATIVE", "label": "Another option", "recommended": False, **alt_m})

    return _result(pack, src, dst, src_d, dst_d, routes, flags, _explain(best_m, fast_m, same), state, mode)


def _dist(m: float) -> str:
    return f"{m / 1000:.1f} km" if m >= 1000 else f"{round(m)} m"


def _count(n: int, one: str, many: str) -> str:
    return f"{n} {one if n == 1 else many}"


def _explain(best: dict, fast: dict | None, same: bool) -> list[str]:
    lines = []
    if same or fast is None:
        lines.append("The fastest route is also the lowest-exposure route under current conditions.")
    else:
        extra_min = round(best["etaMin"] - fast["etaMin"], 1)
        extra_m = best["lengthM"] - fast["lengthM"]
        if extra_min > 0:
            lines.append(f"It takes {extra_min} min longer than the fastest route ({_dist(abs(extra_m))} {'more' if extra_m >= 0 else 'less'} distance).")
        exp_fast, exp_best = round(fast["exposure"] * 100), round(best["exposure"] * 100)
        avoided = fast["highRiskM"] - best["highRiskM"]
        if exp_fast > exp_best:
            lines.append(f"It lowers average flood exposure from {exp_fast}% to {exp_best}%.")
        if avoided > 0:
            lines.append(f"It avoids {_dist(avoided)} of high-risk road.")
        if exp_fast <= exp_best and avoided <= 0:
            lines.append("Both routes carry similar flood exposure; the recommended one has the lower combined time-and-risk cost.")
        if fast["floodBlockedSegments"]:
            lines.append(f"The fastest route goes through {_count(fast['floodBlockedSegments'], 'stretch', 'stretches')} with confirmed deep water.")
        if fast["underpasses"] > best["underpasses"]:
            lines.append(f"It skips {_count(fast['underpasses'] - best['underpasses'], 'underpass', 'underpasses')}, which tend to flood first.")
    if best["highRiskM"] > 0:
        lines.append(f"{_dist(best['highRiskM'])} of this route is still on high-risk roads — there was no way around them.")
    return lines


def _result(pack, src, dst, src_d, dst_d, routes, flags, explanation, state: RiskState, mode: str) -> dict:
    return {
        "mode": state.mode,
        "travelMode": mode,
        "snapped": {
            "origin": {"lat": pack.nodes[src][0], "lon": pack.nodes[src][1], "distanceM": round(src_d)},
            "destination": {"lat": pack.nodes[dst][0], "lon": pack.nodes[dst][1], "distanceM": round(dst_d)},
        },
        "routes": routes,
        "explanation": explanation + [DISCLAIMER],
        "flags": flags,
        "confidence": "LOW" if state.rain.get("state") in ("STALE", "UNAVAILABLE") else "MEDIUM",
    }
