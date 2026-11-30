"""All HTTP endpoints. Every response is JSON; errors use {"error": {code, message, details, requestId}}."""

from __future__ import annotations

import time

from app.api.http import ApiError, Request, Response, Router
from app.api.scenario import parse_scenario
from app.api.validation import Validator, location
from app.config import get_settings
from app.data.loader import get_pack
from app.risk.engine import ROAD_CONDITION_NAMES, WEIGHTS_VERSION, RiskState, summary
from app.risk.evidence import assess
from app.routing.router import RoutingError, plan
from app.services import auth, incidents as incident_svc, triage
from app.services.state import live_state, scenario_state, since_id
from app.services.store import ConflictError, get_store
from app.shelters.ranking import rank
from app.utils.timeutil import iso, utcnow

VERSION = "1.0.0"
router = Router()


# ------------------------------------------------------------------- helpers

def ok(body, status: int = 200) -> Response:
    return Response(status, body)


def require_responder(req: Request) -> dict:
    header = req.headers.get("authorization", "")
    if not header.lower().startswith("bearer "):
        raise ApiError(401, "UNAUTHENTICATED", "Please sign in as a responder to do this.")
    claims = auth.verify_token(header[7:].strip())
    if claims is None:
        raise ApiError(401, "UNAUTHENTICATED", "Your session has expired. Please sign in again.")
    return claims


RATE_LIMIT_MESSAGES = {
    "report": "You've sent several reports in the last few minutes. Please wait a little before sending another.",
    "login": "Too many sign-in attempts. Please wait a few minutes and try again.",
}


def rate_limit(req: Request, bucket: str, limit: int) -> None:
    s = get_settings()
    window = int(time.time() // s.rate_window_s)
    if get_store().hit_rate_limit(f"{bucket}#{auth.client_key(req.source_ip)}", window, limit):
        retry = s.rate_window_s - int(time.time() % s.rate_window_s)
        raise ApiError(429, "RATE_LIMITED", RATE_LIMIT_MESSAGES.get(bucket, "Too many requests. Please wait a moment."),
                       headers={"Retry-After": str(retry)})


def rain_view(state: RiskState) -> dict:
    r = state.rain
    cls = {"LIVE": "LIVE", "SIMULATED": "SIMULATED", "STALE": "STALE"}.get(r.get("state"), "UNAVAILABLE")
    return {
        "intensityMmHr": r.get("r1"), "last3hMm": r.get("r3"), "last24hMm": r.get("r24"),
        "hazard": round(state.rain_r, 3), "state": r.get("state"), "ageMin": r.get("ageMin"),
        "provenance": {"class": cls, "source": r.get("source"), "observedAt": r.get("observedAt"),
                       "fetchedAt": r.get("fetchedAt")},
    }


def zones_payload(state: RiskState) -> dict:
    pack = get_pack()
    roads = []
    for sid, rho in enumerate(state.seg_rho):
        bd, bw = sid in state.blocked["drive"], sid in state.blocked["walk"]
        cond = state.condition[sid] if state.condition else 0
        if rho >= 0.15 or bd or bw or cond:
            roads.append([sid, round(rho, 2), int(bd), int(bw), cond])
    zone_prov = {"class": "SIMULATED" if state.mode == "SIMULATED" else "LIVE",
                 "source": "NIVARA rule-based index " + WEIGHTS_VERSION}
    return {
        "mode": state.mode,
        "generatedAt": iso(utcnow()),
        "weights": WEIGHTS_VERSION,
        "indexNote": "A prototype estimate from 0 to 100, not a measured probability of flooding.",
        "rain": rain_view(state),
        "zones": [{**z, "provenance": zone_prov} for z in state.zones],
        "roads": roads,
        "closures": sorted(state.closures),
        "summary": summary(state.zones),
        "pack": pack.config["packId"],
    }


def _with_evidence(item: dict, evidence: dict) -> dict:
    """Public view of a report plus its evidence assessment (None once rejected or older than a day)."""
    ev = evidence.get(item["id"])
    return {**incident_svc.public_view(item), "evidence": ev.to_dict() if ev else None}


def closure_view(c: dict) -> dict:
    return {**c, "provenance": {"class": "VERIFIED", "source": "Road closure entered by a responder"}}


# ----------------------------------------------------------------- endpoints

@router.route("GET", "/health")
def health(req: Request) -> Response:
    pack = get_pack()
    weather = get_store().get_weather()
    return ok({"status": "ok", "version": VERSION, "time": iso(utcnow()), "store": get_settings().store,
               "pack": pack.config["packId"], "osmSnapshot": pack.config["osmSnapshot"],
               "rainCachedAt": weather.get("fetchedAt") if weather else None})


@router.route("GET", "/api/v1/meta")
def meta(req: Request) -> Response:
    pack = get_pack()
    return ok({
        "pack": pack.config,
        "history": pack.history,
        "places": pack.places,
        "categories": list(incident_svc.CATEGORIES),
        "severities": incident_svc.SEVERITY_LABELS,
        "weights": WEIGHTS_VERSION,
        "levels": {"LOW": [0, 24], "MODERATE": [25, 49], "HIGH": [50, 74], "CRITICAL": [75, 100]},
    })


@router.route("GET", "/api/v1/zones")
def zones(req: Request) -> Response:
    return ok(zones_payload(live_state()))


@router.route("GET", "/api/v1/incidents")
def list_incidents(req: Request) -> Response:
    try:
        hours = float(req.query.get("sinceHours", "48"))
    except ValueError:
        raise ApiError(400, "VALIDATION_ERROR", "sinceHours must be a number.")
    hours = max(1.0, min(168.0, hours))
    status = req.query.get("status")
    if status and status not in ("UNVERIFIED", "VERIFIED", "REJECTED"):
        raise ApiError(400, "VALIDATION_ERROR", "status must be UNVERIFIED, VERIFIED or REJECTED.")
    items = get_store().list_incidents(since_id(hours))
    if status:
        items = [i for i in items if i["status"] == status]
    items.sort(key=lambda i: i["id"], reverse=True)
    evidence = assess(get_pack(), items, utcnow())
    return ok({"incidents": [_with_evidence(i, evidence) for i in items], "count": len(items)})


@router.route("POST", "/api/v1/incidents")
def create_incident(req: Request) -> Response:
    data = req.json()
    v = Validator(data)
    v.no_extra({"lat", "lon", "severity", "category", "description", "website"})
    lat = v.number("lat", -90, 90)
    lon = v.number("lon", -180, 180)
    severity = v.integer("severity", 1, 4)
    category = v.choice("category", incident_svc.CATEGORIES, required=False, default="WATERLOGGING")
    description = v.text("description", 280)
    honeypot = v.text("website", 200)
    v.raise_if_errors()
    if honeypot:
        raise ApiError(400, "VALIDATION_ERROR", "The report could not be accepted.")
    pack = get_pack()
    if not pack.in_bbox(lat, lon):
        raise ApiError(422, "OUTSIDE_PILOT_AREA", "That spot is outside the area NIVARA covers (Dadar, Sion, Kurla and BKC).")
    zone_id = pack.zone_of(lat, lon)
    if zone_id is None or pack.nearest_node(lat, lon, max_m=300) is None:
        raise ApiError(422, "OUTSIDE_NETWORK", "Please pick a spot on or near a road — this one is more than 300 m from any mapped road.")
    rate_limit(req, "report", get_settings().reports_per_window)
    item = incident_svc.create({"lat": lat, "lon": lon, "severity": severity, "category": category,
                                "description": description}, zone_id, auth.client_key(req.source_ip))
    body = incident_svc.public_view(item)
    body["message"] = "Report submitted. It is on the map now, marked unverified until a responder checks it."
    return ok(body, 201)


@router.route("GET", "/api/v1/incidents/{id}")
def get_incident(req: Request) -> Response:
    item = get_store().get_incident(req.params["id"])
    if item is None:
        raise ApiError(404, "NOT_FOUND", "That report no longer exists.")
    nearby = get_store().list_incidents(since_id(48))
    evidence = assess(get_pack(), nearby if any(i["id"] == item["id"] for i in nearby) else nearby + [item], utcnow())
    return ok({**_with_evidence(item, evidence), "audit": get_store().list_audit(item["id"])})


@router.route("PATCH", "/api/v1/incidents/{id}/verify")
def verify_incident(req: Request) -> Response:
    claims = require_responder(req)
    v = Validator(req.json())
    v.no_extra({"decision", "note"})
    decision = v.choice("decision", incident_svc.DECISIONS)
    note = v.text("note", 280)
    v.raise_if_errors()
    try:
        item = incident_svc.review(req.params["id"], decision, note, claims["sub"])
    except KeyError:
        raise ApiError(404, "NOT_FOUND", "That report no longer exists.")
    except ConflictError as err:
        raise ApiError(409, "INVALID_TRANSITION", f"Someone has already reviewed this report (it is {err.args[0].lower()}).")
    return ok(incident_svc.public_view(item))


@router.route("GET", "/api/v1/shelters")
def shelters(req: Request) -> Response:
    pack = get_pack()
    try:
        lat = float(req.query.get("lat", pack.config["center"]["lat"]))
        lon = float(req.query.get("lon", pack.config["center"]["lon"]))
    except ValueError:
        raise ApiError(400, "VALIDATION_ERROR", "lat and lon must be numbers.")
    mode = req.query.get("mode", "walk")
    if mode not in ("walk", "drive"):
        raise ApiError(400, "VALIDATION_ERROR", "mode must be walk or drive.")
    step_free = req.query.get("stepFree", "false").lower() == "true"
    try:
        return ok(rank(pack, live_state(), lat, lon, mode, step_free))
    except RoutingError as err:
        raise ApiError(422, err.code, err.message)


def _route_request(v: Validator) -> tuple[dict | None, dict | None, str]:
    origin = location(v, "origin")
    destination = location(v, "destination")
    mode = v.choice("mode", ("walk", "drive"), required=False, default="walk")
    return origin, destination, mode


@router.route("POST", "/api/v1/routes")
def routes(req: Request) -> Response:
    v = Validator(req.json())
    v.no_extra({"origin", "destination", "mode", "scenario"})
    origin, destination, mode = _route_request(v)
    scenario = parse_scenario(v.obj("scenario"), v) if "scenario" in v.data and v.data["scenario"] is not None else None
    v.raise_if_errors()
    state = scenario_state(scenario)[0] if scenario else live_state()
    try:
        return ok(plan(get_pack(), state, origin, destination, mode))
    except RoutingError as err:
        raise ApiError(422, err.code, err.message)


@router.route("POST", "/api/v1/scenarios/simulate")
def simulate(req: Request) -> Response:
    v = Validator(req.json())
    v.no_extra({"scenario", "route", "sheltersFrom"})
    scenario = parse_scenario(v.obj("scenario"), v)
    route_req = None
    if v.data.get("route") is not None:
        rv = v.obj("route")
        route_req = _route_request(rv)
        v.merge(rv)
    shelters_from = location(v, "sheltersFrom") if v.data.get("sheltersFrom") is not None else None
    shelter_mode = route_req[2] if route_req else "walk"
    v.raise_if_errors()

    sim, sim_incidents, live = scenario_state(scenario)
    pack = get_pack()
    body = zones_payload(sim)
    body["scenario"] = {**scenario, "shelterOverrides": [{"id": k, **o} for k, o in scenario["shelterOverrides"].items()]}
    body["simulatedIncidents"] = [{**i, "severityLabel": incident_svc.SEVERITY_LABELS[i["severity"]]} for i in sim_incidents]
    body["comparison"] = {"live": summary(live.zones), "simulated": summary(sim.zones)}
    if route_req:
        try:
            body["route"] = plan(pack, sim, route_req[0], route_req[1], route_req[2])
        except RoutingError as err:
            body["route"] = {"error": {"code": err.code, "message": err.message}}
    if shelters_from:
        try:
            body["shelters"] = rank(pack, sim, shelters_from["lat"], shelters_from["lon"], shelter_mode, False,
                                    scenario["shelterOverrides"])
        except RoutingError as err:
            body["shelters"] = {"error": {"code": err.code, "message": err.message}}
    return ok(body)


@router.route("GET", "/api/v1/closures")
def list_closures(req: Request) -> Response:
    return ok({"closures": [closure_view(c) for c in get_store().list_closures()]})


@router.route("POST", "/api/v1/closures")
def add_closure(req: Request) -> Response:
    claims = require_responder(req)
    v = Validator(req.json())
    v.no_extra({"segmentId", "reason"})
    sid = v.integer("segmentId", 0, len(get_pack().segments) - 1)
    reason = v.text("reason", 200)
    v.raise_if_errors()
    seg = get_pack().segments[sid]
    item = {"segmentId": sid, "roadName": seg.name or seg.highway, "reason": reason or "Closed by responder",
            "createdAt": iso(utcnow()), "createdBy": claims["sub"]}
    get_store().put_closure(item)
    return ok(closure_view(item), 201)


@router.route("DELETE", "/api/v1/closures/{segmentId}")
def remove_closure(req: Request) -> Response:
    require_responder(req)
    try:
        sid = int(req.params["segmentId"])
    except ValueError:
        raise ApiError(400, "VALIDATION_ERROR", "segmentId must be an integer.")
    if not get_store().delete_closure(sid):
        raise ApiError(404, "NOT_FOUND", "That road is not closed.")
    return ok({"segmentId": sid, "removed": True})


@router.route("POST", "/api/v1/auth/login")
def login(req: Request) -> Response:
    v = Validator(req.json())
    v.no_extra({"username", "password"})
    username = v.text("username", 64, required=True)
    password = v.text("password", 128, required=True)
    v.raise_if_errors()
    rate_limit(req, "login", 10)
    if not auth.authenticate(username, password):
        raise ApiError(401, "INVALID_CREDENTIALS", "Username or password is incorrect.")
    token, exp = auth.issue_token(username)
    return ok({"token": token, "expiresAt": exp, "username": username, "role": "responder"})


@router.route("GET", "/api/v1/auth/me")
def me(req: Request) -> Response:
    claims = require_responder(req)
    return ok({"username": claims["sub"], "role": claims["role"], "expiresAt": claims["exp"]})


@router.route("POST", "/api/v1/demo/reset")
def demo_reset(req: Request) -> Response:
    require_responder(req)
    pack = get_pack()

    def nearest(lat, lon):
        n = pack.nearest_node(lat, lon)
        return pack.nodes[n[0]] if n else None

    created = incident_svc.reset_demo(pack.zone_of, nearest)
    return ok({"seeded": len(created), "incidents": [incident_svc.public_view(i) for i in created]})


@router.route("GET", "/api/v1/roads/{segmentId}")
def road_detail(req: Request) -> Response:
    """What NIVARA knows about one road segment right now, and how sure it is."""
    pack = get_pack()
    try:
        sid = int(req.params["segmentId"])
        seg = pack.segments[sid]
    except (ValueError, IndexError):
        raise ApiError(404, "NOT_FOUND", "There is no road segment with that id.")
    state = live_state()
    linked = [i for i in state.incidents if i["id"] in state.road_reports.get(sid, [])]
    reports = []
    for inc in sorted(linked, key=lambda i: i["id"], reverse=True):
        ev = state.evidence[inc["id"]]
        reports.append({"id": inc["id"], "status": inc["status"], "severityLabel": incident_svc.SEVERITY_LABELS[inc["severity"]],
                        "ageMin": round(ev.age_min), "stale": ev.stale, "confidence": ev.level,
                        "snapDistanceM": None if ev.snap_m is None else round(ev.snap_m)})
    closure = next((c for c in get_store().list_closures() if int(c["segmentId"]) == sid), None)
    condition = state.condition[sid]
    return ok({
        "segmentId": sid, "name": seg.name or None, "roadType": seg.highway, "lengthM": round(seg.length),
        "underpass": seg.underpass, "bridge": seg.bridge,
        "condition": ROAD_CONDITION_NAMES[condition],
        "risk": round(state.seg_rho[sid], 2),
        "blockedFor": [m for m in ("drive", "walk") if sid in state.blocked[m]],
        "closure": closure_view(closure) if closure else None,
        "reports": reports,
        "latestReportAgeMin": min((r["ageMin"] for r in reports), default=None),
        "informationConfidence": max((state.evidence[i["id"]].level for i in linked),
                                     key=["LOW", "MEDIUM", "HIGH"].index, default=None),
        "note": ("Reports are linked to the nearest mapped road within 60 m; a report between two roads may be linked to both."
                 if reports else "No recent reports on this road. Its risk comes from the zone it is in."),
        "mode": "LIVE",
    })


@router.route("GET", "/api/v1/responder/queue")
def responder_queue(req: Request) -> Response:
    require_responder(req)
    items = get_store().list_incidents(since_id(48))
    return ok(triage.queue(get_pack(), items, utcnow()))


@router.route("GET", "/api/v1/insights")
def insights(req: Request) -> Response:
    pack = get_pack()
    state = live_state()
    items = get_store().list_incidents(since_id(48))
    return ok(triage.insights(pack, items, state, utcnow()))

