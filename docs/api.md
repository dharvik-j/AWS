# API reference

Base URL: `http://localhost:8000` locally, or the Lambda Function URL in AWS. All bodies are JSON. Times are UTC ISO-8601 (`2026-11-29T05:11:07Z`); the app shows them in IST. Coordinates are WGS84 `lat`/`lon`.

Errors always look like this:

```json
{ "error": { "code": "VALIDATION_ERROR", "message": "Some details need fixing: severity must be between 1 and 4.",
             "details": [{ "field": "severity", "issue": "must be between 1 and 4" }], "requestId": "a1b2c3d4e5f6a7b8" } }
```

**Regions.** Endpoints that need a road network (zones, roads, routes, shelters, simulator, closures, responder queue, insights, demo reset) work on one *operational region* — pass `?region=<id>` in the query or `"region"` in the body. Without it they use `mumbai-pilot`, so older clients keep working. National endpoints (coverage, states, districts, search, weather, region listings) take no region.

Every response carries an `X-Request-Id` header that matches the Lambda log line.

| Code | HTTP | When |
|---|---|---|
| `VALIDATION_ERROR` / `INVALID_JSON` | 400 | Bad or missing fields |
| `UNAUTHENTICATED` / `INVALID_CREDENTIALS` | 401 | Responder action without a valid token / wrong password |
| `NOT_FOUND` | 404 | Unknown report or route |
| `INVALID_TRANSITION` | 409 | Report was already verified or rejected |
| `PAYLOAD_TOO_LARGE` | 413 | Body over 16 KB |
| `REGION_NOT_OPERATIONAL` | 404 | Unknown region id, or a place without a road network asked for something that needs one |
| `NO_DEMO_DATA` | 400 | Demo reset outside the Mumbai pilot |
| `OUTSIDE_INDIA` | 422 | Point outside India |
| `OUTSIDE_NETWORK` / `SAME_LOCATION` | 422 | Report more than 300 m from a mapped road / identical route ends |
| `CROSS_REGION` | 422 | Route ends are in two different regions — intercity routing isn't supported |
| `WRONG_REGION` | 422 | Route ends are in a different region from the one asked for |
| `NO_ROAD_NETWORK` | 422 | Route asked for where NIVARA has no road network |
| `OUTSIDE_COVERAGE` | 422 | A route end is outside the region's road network |
| `RATE_LIMITED` | 429 | Too many reports or sign-ins; see `Retry-After` |
| `INTERNAL` | 500 | Logged with the request id |

## Endpoints

| Method | Path | Auth | Purpose |
|---|---|---|---|
| GET | `/health` | — | Liveness, version, storage mode, map-data snapshot date |
| GET | `/api/v1/coverage` | — | National picture: counts of registered states/UTs, districts and cities; every operational region with its coverage class, layers and what's missing |
| GET | `/api/v1/states` | — | All states and UTs (ISO 3166-2 id, type, centre, approximate box, number of operational regions) |
| GET | `/api/v1/districts?state=IN-TN` | — | Districts of a state |
| GET | `/api/v1/locations/search?q=chennai` | — | Ranked places: operational regions first, then states, cities, districts — each with its state, so same-named places are told apart |
| GET | `/api/v1/locations/resolve?lat=&lon=` | — | What NIVARA has at a point: the operational region, or the base place with `BASE_MAP_ONLY` |
| GET | `/api/v1/weather?lat=&lon=` | — | Live rainfall at any point in India (cached per 0.1° cell for 15 min) |
| GET | `/api/v1/regions` | — | Operational regions with coverage |
| GET | `/api/v1/regions/{id}` | — | One region's coverage summary |
| GET | `/api/v1/regions/{id}/zones` · `/incidents` · `/shelters` | — | Region-scoped zones, reports and shelters. `/incidents` also works for base places (`city:…`, `state:IN-XX`) |
| GET | `/api/v1/meta` | — | Region area, cited historical spots, stations/hospitals, categories, severity labels |
| GET | `/api/v1/zones` | — | Live score for every zone; roads as `[segmentId, risk, blockedDrive, blockedWalk, condition]` (condition 0 no reports · 1 unchecked report · 2 checked report · 3 confirmed deep water · 4 closed) |
| GET | `/api/v1/roads/{segmentId}` | — | One road: condition, risk, travel modes it is closed to, linked reports with age and confidence, closure details |
| GET | `/api/v1/insights` | — | Situation figures from stored records (demo data excluded): reports by status, stale, corroborated, review time, roads, zones, shelters |
| GET | `/api/v1/responder/queue` | Responder | Reports split into `pending` (by priority, with reason), `stale`, `verified`, `rejected`, each with its evidence |
| GET | `/api/v1/incidents?sinceHours=48&status=` | — | Reports, newest first, each with an `evidence` assessment (hazard, freshness, stale, confidence with factors, corroboration, linked road segments) |
| POST | `/api/v1/incidents` | — (rate-limited) | Submit a report |
| GET | `/api/v1/incidents/{id}` | — | One report with its review history |
| PATCH | `/api/v1/incidents/{id}/verify` | Responder | `{"decision": "VERIFIED" \| "REJECTED", "note": "..."}` |
| GET | `/api/v1/shelters?lat=&lon=&mode=walk\|drive&stepFree=false` | — | Ranked shelters from a point |
| POST | `/api/v1/routes` | — | Route options; optional `scenario` runs it against a simulation |
| POST | `/api/v1/scenarios/simulate` | — | Zones, roads and optionally route + shelters for a scenario; nothing is saved |
| GET | `/api/v1/closures` | — | Current road closures |
| POST | `/api/v1/closures` | Responder | `{"segmentId": 4032, "reason": "..."}` |
| DELETE | `/api/v1/closures/{segmentId}` | Responder | Reopen a road |
| POST | `/api/v1/auth/login` | — (rate-limited) | `{"username", "password"}` → `{"token", "expiresAt"}` (8 hours) |
| GET | `/api/v1/auth/me` | Responder | Who the token belongs to |
| POST | `/api/v1/demo/reset` | Responder | Replace the six demo reports; real reports are untouched |

Responder endpoints take `Authorization: Bearer <token>`.

## Examples

### Submit a report

```http
POST /api/v1/incidents
{ "lat": 19.04352, "lon": 72.86185, "severity": 2, "category": "WATERLOGGING", "description": "Water above knee near the bus stop" }
```

`severity`: 1 ankle-deep, 2 knee-deep, 3 waist-deep, 4 above waist / vehicles stalled. `category`: `WATERLOGGING`, `DRAIN_OVERFLOW`, `ROAD_IMPASSABLE`, `PEOPLE_STRANDED`, `OTHER`. The point can be anywhere in India. Inside an operational region it must be within 300 m of a road and is linked to a zone and road segments. Elsewhere it is stored under the city or state it falls in (`regionId` like `city:osm-n123` or `state:IN-TS`), shown on the map, and the response says it can't affect routes because there is no road network there yet.

```json
{ "id": "mumbai-pilot~1795963857039a1b2c3", "regionId": "mumbai-pilot", "status": "UNVERIFIED", "zoneId": "Z097", "severity": 2, "severityLabel": "Knee-deep",
  "provenance": { "class": "COMMUNITY_REPORTED", "source": "Citizen report, not yet verified" },
  "message": "Report submitted. It is on the map now, marked unverified until a responder checks it." }
```

### Plan a route

```http
POST /api/v1/routes
{ "region": "mumbai-pilot", "origin": { "lat": 19.01625, "lon": 72.85223 }, "destination": { "lat": 19.06528, "lon": 72.87938 }, "mode": "drive" }
```

Both ends must be inside the same region's road network; otherwise the error says why (`CROSS_REGION`, `WRONG_REGION`, `NO_ROAD_NETWORK`, `OUTSIDE_COVERAGE`).

Returns up to three options — `BALANCED` (recommended), `SHORTEST` (ignores flooding, for comparison) and `LOWEST_DISRUPTION` — each with `etaMin`, `lengthM`, `exposure` (length-weighted average risk 0–1), `highRiskM`, `floodBlockedSegments`, `evidence` (stretches with checked/unchecked reports, linked reports, distance with no recent information), `information` (level and sentence), `segmentIds` and `geometry` (`[lat, lon]` pairs). Also `comparison` (extra distance/time vs. shortest, deep-water and reported stretches avoided, closures avoided) and an `explanation` list generated from those numbers.

### Run a scenario

```http
POST /api/v1/scenarios/simulate
{ "scenario": { "rainfall": { "intensityMmHr": 75, "accumulated24hMm": 220 },
                "incidents": { "count": 6, "severity": 2, "status": "VERIFIED" },
                "closures": [4032], "includeLive": true },
  "route": { "origin": {...}, "destination": {...}, "mode": "drive" },
  "sheltersFrom": { "lat": 19.0465, "lon": 72.8633 } }
```

Limits: intensity 0–200 mm/h, 24-hour total 0–1000 mm, up to 40 generated reports, up to 200 closures. The response has the `/zones` shape plus `simulatedIncidents`, `comparison` (zone counts now vs. simulated), `route` and `shelters`; `mode` is `SIMULATED` everywhere.
