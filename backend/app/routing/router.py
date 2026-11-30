"""Evidence-aware A* routing over the OSM road graph.

Three strategies are computed and compared:

  SHORTEST           cost = length                        (ignores flood information; respects closures)
  BALANCED           cost = time * (1 + 4 * rho^2) + P    (the recommendation)
  LOWEST_DISRUPTION  cost = time * (1 + 25 * rho^2) + P   (accepts a long detour to stay off risky roads)

  time = length / speed (walk 4.5 km/h, drive by road class)
  rho  = segment disruption 0..1 from the risk engine: zone score, plus linked reports
         weighted by hazard x trust x freshness (see app/risk/evidence.py)
  P    = 60 s on underpasses while it is raining meaningfully

Closed roads are removed for every strategy. Roads with fresh, verified deep water are removed for
BALANCED and LOWEST_DISRUPTION; unverified reports only raise rho, they never block a road.
The weights are documented prototype choices, not calibrated flood penalties.
"""

from __future__ import annotations

import heapq
from dataclasses import dataclass

from app.data.loader import CityPack, WALK_SPEED_KMH, segment_speed_ms
from app.risk.engine import ROAD_CLOSED, ROAD_IMPASSABLE, ROAD_UNVERIFIED, ROAD_VERIFIED, RiskState
from app.utils.geo import haversine

ALPHA_RECOMMENDED = 4.0
ALPHA_LOWEST_DISRUPTION = 25.0
UNDERPASS_PENALTY_S = 60.0
HIGH_RISK_RHO = 0.5
SAME_ROUTE_OVERLAP = 0.9
DISCLAIMER = "Lower reported disruption is not a guarantee of safety. Follow official instructions and call 112 in an emergency."

STRATEGIES = {
    "SHORTEST": {"id": "A", "label": "Shortest distance (ignores flooding)", "alpha": 0.0, "flood_blocks": False, "distance": True},
    "BALANCED": {"id": "B", "label": "Recommended", "alpha": ALPHA_RECOMMENDED, "flood_blocks": True, "distance": False},
    "LOWEST_DISRUPTION": {"id": "C", "label": "Lowest reported disruption", "alpha": ALPHA_LOWEST_DISRUPTION, "flood_blocks": True, "distance": False},
}


class RoutingError(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


@dataclass
class Path:
    steps: list[tuple[int, bool]]  # (segment id, travelled u->v)
    cost: float


def _edge_cost(pack: CityPack, state: RiskState, sid: int, mode: str, alpha: float,
               mult: dict[int, float] | None = None, by_distance: bool = False) -> float:
    seg = pack.segments[sid]
    if by_distance:
        return seg.length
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


def astar(pack: CityPack, state: RiskState, src: int, dst: int, mode: str, alpha: float, use_flood_blocks: bool,
          mult: dict[int, float] | None = None, by_distance: bool = False, blocked: set[int] | None = None) -> Path | None:
    adj = pack.walk_adj if mode == "walk" else pack.drive_adj
    blocked = _blocked_set(state, mode, use_flood_blocks) if blocked is None else blocked
    vmax = (WALK_SPEED_KMH if mode == "walk" else pack.max_speed_kmh) / 3.6
    dlat, dlon = pack.nodes[dst]

    # Admissible heuristics: straight-line distance never exceeds road distance, and every
    # time-based cost is at least the free-flow time at the fastest speed in the graph.
    def h(n: int) -> float:
        lat, lon = pack.nodes[n]
        d = haversine(lat, lon, dlat, dlon)
        return d if by_distance else d / vmax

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
            nc = cost + _edge_cost(pack, state, sid, mode, alpha, mult, by_distance)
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
            nc = cost + _edge_cost(pack, state, sid, mode, ALPHA_RECOMMENDED)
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
    length = eta = weighted = high = unreported_m = 0.0
    max_rho = 0.0
    flood_blocked = closures = underpasses = 0
    verified_reported = unverified_reported = 0
    reports: set[str] = set()
    geometry: list[list[float]] = []
    names: dict[str, float] = {}
    condition = state.condition or [0] * len(pack.segments)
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
        c = condition[sid]
        if c in (ROAD_VERIFIED, ROAD_IMPASSABLE):
            verified_reported += 1
        elif c == ROAD_UNVERIFIED:
            unverified_reported += 1
        elif c != ROAD_CLOSED:
            unreported_m += seg.length
        reports.update(state.road_reports.get(sid, []))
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
        "evidence": {
            "verifiedReportSegments": verified_reported,
            "unverifiedReportSegments": unverified_reported,
            "reportsOnRoute": len(reports),
            "noRecentInformationM": round(unreported_m),
        },
        "via": [n for n, _ in sorted(names.items(), key=lambda kv: -kv[1])[:3]],
        "segmentIds": [sid for sid, _ in path.steps],
        "geometry": geometry,
    }


def information(m: dict, state: RiskState) -> dict:
    """What the evidence along a route does and doesn't tell the user."""
    ev = m["evidence"]
    if state.rain.get("state") in ("STALE", "UNAVAILABLE"):
        return {"level": "INCOMPLETE", "text": "Route information incomplete: live rainfall is unavailable, so risk is based on reports and terrain only."}
    reported = ev["verifiedReportSegments"] + ev["unverifiedReportSegments"]
    if reported:
        unverified = ev["unverifiedReportSegments"]
        tail = f", {unverified} not yet checked" if unverified else ", all checked by responders"
        return {"level": "REPORTED_DISRUPTION",
                "text": f"Passes {_count(reported, 'stretch', 'stretches')} with reported flooding{tail}."}
    if m["highRiskM"] > 0:
        return {"level": "UNVERIFIED_RISK",
                "text": f"No reports on this route, but {_dist(m['highRiskM'])} runs through high-risk zones. Conditions not verified."}
    return {"level": "LOWER_REPORTED_DISRUPTION", "text": "No reported disruption on this route. Conditions are not verified."}


def snap(pack: CityPack, lat: float, lon: float, mode: str, label: str) -> tuple[int, float]:
    if not pack.in_bbox(lat, lon):
        raise RoutingError("OUTSIDE_PILOT_AREA", f"The {label} is outside the area NIVARA covers (Dadar, Sion, Kurla and BKC).")
    found = pack.nearest_node(lat, lon, drive_only=(mode == "drive"))
    if found is None:
        raise RoutingError("OUTSIDE_NETWORK", f"The {label} is more than 400 m from any mapped road. Pick a point on or near a road.")
    return found


def _overlap(a: dict, b: dict, pack: CityPack) -> float:
    ids = set(b["segmentIds"])
    shared = sum(pack.segments[s].length for s in a["segmentIds"] if s in ids)
    return shared / max(1.0, a["lengthM"])


def plan(pack: CityPack, state: RiskState, origin: dict, destination: dict, mode: str) -> dict:
    src, src_d = snap(pack, origin["lat"], origin["lon"], mode, "start point")
    dst, dst_d = snap(pack, destination["lat"], destination["lon"], mode, "destination")
    if src == dst:
        raise RoutingError("SAME_LOCATION", "The start and destination are at the same spot on the road network.")

    found: dict[str, dict] = {}
    for key, cfg in STRATEGIES.items():
        path = astar(pack, state, src, dst, mode, alpha=cfg["alpha"], use_flood_blocks=cfg["flood_blocks"], by_distance=cfg["distance"])
        if path is not None:
            m = metrics(pack, state, path, mode)
            found[key] = {"id": cfg["id"], "role": key, "label": cfg["label"], "recommended": key == "BALANCED",
                          **m, "information": information(m, state)}

    flags: list[str] = []
    if not found:
        flags.append("NO_PATH")
        return _result(pack, src, dst, src_d, dst_d, [], flags,
                       ["The current road closures cut these two points off from each other."], state, mode, {})
    if "BALANCED" not in found:
        flags.append("ALL_PATHS_BLOCKED")
        shortest = found["SHORTEST"]
        return _result(pack, src, dst, src_d, dst_d, [shortest], flags, [
            "Every route we know of goes through confirmed deep water. If you can, stay where you are or check the Shelters tab.",
        ], state, mode, {})

    best = found["BALANCED"]
    routes = [best]
    shortest = found.get("SHORTEST")
    if shortest and _overlap(shortest, best, pack) < SAME_ROUTE_OVERLAP:
        routes.append(shortest)
    lowest = found.get("LOWEST_DISRUPTION")
    if lowest and _overlap(lowest, best, pack) < SAME_ROUTE_OVERLAP and not (shortest and lowest["segmentIds"] == shortest["segmentIds"]):
        routes.append(lowest)

    comparison = _compare(pack, state, src, dst, mode, best, shortest)
    return _result(pack, src, dst, src_d, dst_d, routes, flags, _explain(best, shortest, lowest, routes, comparison), state, mode, comparison)


def _compare(pack: CityPack, state: RiskState, src: int, dst: int, mode: str, best: dict, shortest: dict | None) -> dict:
    """Measured trade-off of the recommendation against the shortest route, plus closures it avoids."""
    if shortest is None:
        return {}
    # the path someone unaware of any closures or flooding would take
    unaware = astar(pack, state, src, dst, mode, alpha=0.0, use_flood_blocks=False, by_distance=True, blocked=set())
    unaware_ids = [sid for sid, _ in unaware.steps] if unaware else []
    closures_avoided = sum(1 for sid in unaware_ids if sid in state.closures)
    best_ids = set(best["segmentIds"])
    sb, ss = best["evidence"], shortest["evidence"]
    return {
        "extraDistanceM": best["lengthM"] - shortest["lengthM"],
        "extraTimeMin": round(best["etaMin"] - shortest["etaMin"], 1),
        "exposureReduction": round(shortest["exposure"] - best["exposure"], 3),
        "highRiskAvoidedM": max(0, shortest["highRiskM"] - best["highRiskM"]),
        "reportedStretchesAvoided": max(0, (ss["verifiedReportSegments"] + ss["unverifiedReportSegments"])
                                           - (sb["verifiedReportSegments"] + sb["unverifiedReportSegments"])),
        "deepWaterStretchesAvoided": max(0, shortest["floodBlockedSegments"] - best["floodBlockedSegments"]),
        "closuresAvoided": sum(1 for sid in unaware_ids if sid in state.closures and sid not in best_ids),
        "closuresOnUnawarePath": closures_avoided,
    }


def _dist(m: float) -> str:
    return f"{m / 1000:.1f} km" if m >= 1000 else f"{round(m)} m"


def _count(n: int, one: str, many: str) -> str:
    return f"{n} {one if n == 1 else many}"


def _explain(best: dict, shortest: dict | None, lowest: dict | None, routes: list[dict], cmp: dict) -> list[str]:
    lines = []
    if shortest is None or shortest not in routes:
        lines.append("The shortest route is also the recommended one under current conditions.")
    else:
        avoided = []
        if cmp["deepWaterStretchesAvoided"]:
            avoided.append(_count(cmp["deepWaterStretchesAvoided"], "stretch", "stretches") + " with confirmed deep water")
        if cmp["reportedStretchesAvoided"] and not cmp["deepWaterStretchesAvoided"]:
            avoided.append(_count(cmp["reportedStretchesAvoided"], "reported waterlogging stretch", "reported waterlogging stretches"))
        if cmp["highRiskAvoidedM"]:
            avoided.append(f"{_dist(cmp['highRiskAvoidedM'])} of high-risk road")
        extra = cmp["extraDistanceM"]
        cost = (f"It is {_dist(extra)} longer" if extra > 0 else f"It is {_dist(-extra)} shorter" if extra < 0 else "It is the same length")
        cost += f" than the shortest route ({cmp['extraTimeMin']:+.1f} min)."
        if avoided:
            lines.append("Recommended route avoids " + " and ".join(avoided) + ". " + cost)
        else:
            lines.append("Recommended route trades a little distance for lower flood risk overall. " + cost)
    if cmp.get("closuresAvoided"):
        lines.append(f"It avoids {_count(cmp['closuresAvoided'], 'road closure', 'road closures')} on the most direct path.")
    if lowest is not None and lowest in routes:
        extra_min = round(lowest["etaMin"] - best["etaMin"], 1)
        if lowest["exposure"] < best["exposure"] - 0.01:
            lines.append(f"The lowest-disruption option lowers average flood risk from {round(best['exposure'] * 100)}% "
                         f"to {round(lowest['exposure'] * 100)}% but takes {extra_min} min longer.")
        else:
            lines.append(f"Another route with similar flood risk is shown too; it takes {extra_min} min longer.")
    if best["highRiskM"] > 0:
        lines.append(f"{_dist(best['highRiskM'])} of this route is still on high-risk roads — there was no way around them.")
    lines.append(best["information"]["text"])
    return lines


def _result(pack, src, dst, src_d, dst_d, routes, flags, explanation, state: RiskState, mode: str, comparison: dict) -> dict:
    return {
        "mode": state.mode,
        "travelMode": mode,
        "snapped": {
            "origin": {"lat": pack.nodes[src][0], "lon": pack.nodes[src][1], "distanceM": round(src_d)},
            "destination": {"lat": pack.nodes[dst][0], "lon": pack.nodes[dst][1], "distanceM": round(dst_d)},
        },
        "routes": routes,
        "comparison": comparison,
        "explanation": explanation + [DISCLAIMER],
        "flags": flags,
        "confidence": "LOW" if state.rain.get("state") in ("STALE", "UNAVAILABLE") else "MEDIUM",
    }
