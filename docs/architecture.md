# Architecture

NIVARA is one static web app and one stateless Python Lambda behind a Lambda Function URL, with DynamoDB for everything that changes and a version-controlled "city pack" for everything that doesn't.

## System diagram

```mermaid
flowchart LR
  subgraph Browser
    UI[React + TypeScript + Leaflet]
  end
  subgraph AWS[AWS ap-south-1]
    AMP[Amplify Hosting\nSPA + static GeoJSON]
    URL[Lambda Function URL\nCORS allow-list]
    FN[Lambda nivara-api\nPython 3.12 arm64, 1 GB]
    DDB[(DynamoDB\nsingle table, 5/5 RCU/WCU, TTL)]
    S3[(S3 private bucket\nLambda package)]
    CW[CloudWatch Logs 7 d\n+ errors alarm]
  end
  OM[Open-Meteo forecast API]
  OSM[OpenStreetMap tiles]

  UI -->|HTML/JS + roads/zones GeoJSON| AMP
  UI -->|JSON| URL --> FN
  UI --> OSM
  FN --> DDB
  FN -->|rain, cached 15 min| OM
  FN --> CW
  S3 -.->|deploy| FN
```

## Request and data flows

```mermaid
sequenceDiagram
  participant B as Browser
  participant L as Lambda
  participant D as DynamoDB
  participant O as Open-Meteo
  B->>L: GET /api/v1/zones (every 30 s)
  L->>D: get WEATHER/LATEST
  alt cache older than 15 min
    L->>O: hourly precipitation (4 s timeout)
    O-->>L: mm/h series
    L->>D: put WEATHER/LATEST
  end
  L->>D: query INC (last 48 h), query CLOSURE
  L->>L: score 210 zones, derive risk of 9,264 road segments
  L-->>B: zones + risky roads + rain provenance
  B->>L: POST /api/v1/incidents
  L->>D: rate-limit counter, put incident (UNVERIFIED)
  B->>L: POST /api/v1/scenarios/simulate {scenario, route, sheltersFrom}
  L->>L: same engine with simulated inputs (nothing persisted)
  L-->>B: zones + roads + routes + shelters, mode SIMULATED
```

## Components

| Layer | Implementation | Notes |
|---|---|---|
| Region packs | `pipeline/build_citypack.py --region <id>` → `data/citypack/<id>/` (configs in `pipeline/regions/`) | OSM roads split at intersections, largest connected component, drive-connectivity via Kosaraju SCC; 300 m hexagon zones (pointy-top axial grid); 7 elevation samples per zone; cited history spots |
| Risk engine | `backend/app/risk/engine.py` | Pure function of (pack, rain, incidents, closures, now) |
| Router | `backend/app/routing/router.py` | A* with admissible haversine/v_max heuristic; penalty-method alternative; templated explanations |
| Shelters | `backend/app/shelters/ranking.py` | One Dijkstra from the user to all shelters |
| API | `backend/app/api/` | Framework-free router shared by Lambda and the local server; explicit validation; request ids; error envelope |
| Storage | `backend/app/services/store.py` | `DynamoStore` (AWS), `FileStore` (local), `MemoryStore` (tests) behind one interface |
| Frontend | `frontend/src/` | `state/AppState.tsx` owns data flow; `map/` draws all vectors through one shared canvas renderer; `features/` holds the six panels |

## Flood disruption index (weights_v1)

```
R  = clamp(max(r1h / 50 mm, r3h / 150 mm, r24h / 204.5 mm))      rain hazard
S  = 0.45·low_relative + 0.25·low_absolute + 0.15·flat + 0.15·near_water   (per zone, from DEM + waterways)
H  = 1 if a cited historical spot is in the zone, 0.5 if in a neighbour
C  = 1 − exp(−Σ status_w · severity/4 · 0.5^(age_h/3))  (zone weight 1, neighbours 0.4)
g  = min(1, R / 0.3)

score = 35·R·(0.4 + 0.6·S) + 15·S·g + 15·H·g + 35·C        (capped at 100)
```

Overrides: verified severity ≥ 3 within 6 h → ≥ 80; verified severity 2 → ≥ 60; three distinct unverified severity ≥ 2 reports within 2 h → ≥ 55. Classes: 0–24 LOW, 25–49 MODERATE, 50–74 HIGH, 75–100 CRITICAL. Confidence is HIGH / MEDIUM / LOW with reasons (rain freshness, verified vs unverified evidence).

Anchors: 50 mm/h is the storm-drain design intensity widely reported for Mumbai; 204.5 mm/24 h is IMD's "extremely heavy" threshold. The weights are expert heuristics and are **not calibrated**.

## Evidence and routing

Report evidence (hazard, confidence, freshness, corroboration, road links), road conditions, the three route strategies and responder triage are documented with every formula in [evidence-and-routing.md](evidence-and-routing.md). The summary below is the balanced (recommended) strategy.

## Route cost

```
cost(edge) = (length / speed) · (1 + 4·ρ²) + 60 s if underpass and R > 0.3
```

ρ = max(zone score/100 over zones the segment crosses, hazard × trust × freshness of each linked report); +0.25·R on underpasses, ×0.3 on bridges/flyovers. Closures are removed for every route; verified knee-deep water (drive) or waist-deep water (walk) within 35 m removes the segment for the recommended route. Unverified reports never block a road. Speeds: trunk 35, primary 30, secondary 25, tertiary 20, residential 15 km/h; walking 4.5 km/h.

## Data model (DynamoDB single table)

| Item | PK | SK | TTL |
|---|---|---|---|
| Incident | `INC#<region>` | `<region>~<epoch ms><hex>` (time-sortable) | 30 days |
| Audit entry | `AUDIT#<id>` | ISO time | 30 days |
| Closure | `CLOSURE#<region>` | zero-padded segment id | — |
| Rain cache | `WEATHER` | 0.1° cell key (`19.0,72.9`) | — |
| Rate-limit counter | `RL#<bucket>#<hashed client>` | window | 1 h |

Access patterns are key-only (no scans, no indexes): incidents in a region since time *t* = `Query PK=INC#<region> AND SK >= <region>~t`. `<region>` is an operational region id (`chennai-south`) or a base place (`city:osm-n123`, `state:IN-TS`), so each city's reports live in their own partition and one city's data can never appear in another's.

## Multi-region design

NIVARA has three levels of geography:

1. **India registry** (`data/india/registry.json`, from OpenStreetMap): every state/UT, district and city with an ISO or OSM id, centre and approximate box. Powers search, the state/district browser and "which state is this point in". Boxes are for navigation only — no boundary is drawn.
2. **Base places** — any registered city or state. Live rainfall comes from Open-Meteo at the exact coordinates; reports are accepted and stored under the place. No road network, so no zones, routing or shelters, and the UI says so.
3. **Operational regions** (`data/citypack/<id>/`) — one pack per region: road graph, zones, waterways, places, candidate shelters, optional cited history. Packs are loaded lazily and cached per Lambda container (`get_pack(region)`, LRU of 8). Graphs are never merged.

Every regional endpoint takes a region id; routes check that both ends are inside that region's network and refuse intercity routes with a specific error instead of inventing a path. Coverage classes (Full / Partial / Base map only / Demonstration / Unavailable) are computed from which layers a pack actually has (`app/services/coverage.py`), not set by hand. Adding a city is a pipeline run: [region-onboarding.md](region-onboarding.md).

## Key decisions and deviations from the blueprint

| Decision | Why | Rejected |
|---|---|---|
| Lambda **Function URL** instead of API Gateway HTTP API | Fewer moving parts, no extra per-request service, CORS built in | API Gateway (kept as an upgrade path for JWT authorizers and per-route throttling) |
| **In-Lambda responder auth** (PBKDF2 hashes in config, HMAC-signed 8 h tokens) instead of Cognito | Zero extra services, no SDK in the browser, real server-side authorisation; responder accounts are few and admin-created | Cognito (good upgrade path), hard-coded frontend passwords (never) |
| **Lazy 15-minute rain cache** instead of EventBridge Scheduler | No idle invocations; the API degrades to STALE on failure | Scheduler + ingest Lambda |
| **Leaflet** instead of MapLibre | Requested stack; one shared canvas renderer handles 9k segments smoothly | MapLibre (vector tiles), Mapbox/Google (keys, billing) |
| **OSM standard raster tiles**, dark-filtered in CSS | No key; light demo usage within the OSM tile policy; attribution shown | CARTO basemaps (now require an API key) |
| **Standard-library backend** | Nothing to compile for Lambda arm64 from Windows; 356 KB package; tests run in < 1 s | FastAPI + Mangum, Pydantic (native wheels) |
| **No XGBoost in production** | No legitimately labelled street-level flood dataset; training on synthetic labels would only copy the rules | Shipping a model with invented accuracy |
| **CloudFormation + Python/boto3 deploy script** | Repeatable, no SAM/Docker/AWS CLI required to deploy | SAM (needs Docker for builds), CDK |

## Why XGBoost is not used

The brief asked to evaluate XGBoost. Without timestamped, street-level flood observations for Mumbai, any trained model's labels would come either from our own rules (circular) or from a handful of press-reported spots (too few, unvalidated). The operational index is therefore the transparent rule engine. The data path for a future model exists: verified reports are stored with timestamps, zone and severity, which is the labelled dataset Mumbai does not openly have today.
