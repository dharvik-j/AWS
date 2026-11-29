# JalRakshak — From flood detection to safer decisions

JalRakshak is a hyperlocal flood-response decision-support platform for Indian cities. For a pilot corridor of Mumbai (Dadar · Sion · Kurla · BKC) it shows which zones and road segments are likely disrupted by waterlogging, lets citizens report flooding without an account, lets responders verify reports and close roads, computes flood-aware routes, ranks nearby shelters, and runs "what-if" storm scenarios on the same engine.

> Student prototype for the Techfest IIT Bombay *Campus to Cloud Hackathon sponsored by AWS*. It is decision support, not an official warning service; no route or place is guaranteed safe. In an emergency call 112.

**New here? Follow [SETUP.md](SETUP.md)** to run it locally or deploy it to AWS.

**Live URL:** _not yet deployed — see [Deployment](#deployment). This line is updated once the AWS deployment is verified._

## What it does

| Module | What works |
|---|---|
| Flood intelligence map | Leaflet map of 210 hexagonal zones, 9,264 real OpenStreetMap road segments, waterways, reports, closures, candidate shelters, cited historical waterlogging spots, routes; layer toggles, legend, zone detail on click |
| Citizen reporting | Location (GPS or map pick), depth (ankle / knee / waist / above waist), category, note; validated client- and server-side; persisted; appears as **UNVERIFIED** |
| Responder verification | Sign-in (server-side PBKDF2 + signed tokens), verify / reject queue with audit trail, live road closures, reset-to-demo-state |
| Flood-risk engine | Explainable 0–100 disruption index per zone (rain, terrain, history, reports), LOW / MODERATE / HIGH / CRITICAL, safety overrides, confidence level, provenance, timestamp |
| Route engine | A* over the road graph; cost = travel time × (1 + 4ρ²) + underpass penalty; closures removed; verified impassable water removed; fastest vs recommended vs alternative with explanation |
| Shelter ranking | One Dijkstra from the user; score = access time + site exposure + route exposure + capacity + data confidence (+ step-free option); unknown capacity stays unknown; demo sites labelled |
| Scenario simulator | Rainfall intensity and 24-h total, number/depth/status of simulated reports, road closures, reset; zones, roads, routes and shelters recompute together; everything labelled **SIMULATED** |

Every data item carries a provenance class: LIVE, COMMUNITY_REPORTED, VERIFIED, SIMULATED, STALE, UNAVAILABLE (plus REFERENCE for static open data). See [docs/data-provenance.md](docs/data-provenance.md).

## Architecture

```
Browser (React + TS + Vite + Tailwind + Leaflet)
   │  static files                    │  JSON over HTTPS
   ▼                                  ▼
AWS Amplify Hosting           AWS Lambda Function URL (CORS)
                                      │
                              Python 3.12 Lambda (stdlib only)
                              risk engine · A* router · shelter ranking
                                      │
                    ┌─────────────────┼─────────────────┐
                    ▼                 ▼                 ▼
              Amazon DynamoDB   City pack bundled   Open-Meteo API
              (reports, audit,  in the package      (live rainfall,
               closures, cache) (OSM graph, zones)   cached 15 min)
```

Details: [docs/architecture.md](docs/architecture.md) · AWS services: [docs/aws-build-summary.md](docs/aws-build-summary.md)

## Repository layout

```
backend/            Python API (framework-free, standard library only)
  app/api/          router, validation, endpoints
  app/risk/         flood disruption index
  app/routing/      A* / Dijkstra route engine
  app/shelters/     shelter ranking
  app/services/     storage (DynamoDB / file / memory), auth, weather, scenarios
  app/handler.py    Lambda entry point;  app/local_server.py  local dev server
  tests/            pytest suite
frontend/           React app (src/map, src/features, src/components, src/state, src/test)
data/citypack/      generated city pack (roads, zones, shelters, history) — committed
pipeline/           city-pack builder (OSM Overpass + Open-Meteo elevation) and cited history spots
infrastructure/     CloudFormation template + one-command deploy script
scripts/            end-to-end journey test (local or live)
docs/               idea brief, AWS build summary, architecture, data provenance, demo script
```

## Local development

Requirements: Python 3.12+ (`py` on Windows), Node 20+.

```powershell
py -m pip install pytest                      # tests only; the backend itself has no dependencies
py backend/scripts/make_responder.py demo-responder   # creates backend/.env with a hashed responder password
py backend/app/local_server.py                # API on http://localhost:8000 (JSON-file storage)
```

```powershell
cd frontend; npm install; npm run dev         # web app on http://localhost:5173
```

The generated responder password is written to `backend/.localdata/responder-credentials.txt` (gitignored). Seed the labelled demo reports from the Responder tab → *Reset to demo state*.

### Environment variables

See [.env.example](.env.example). Backend: `STORE` (`memory` | `file` | `dynamodb`), `TABLE_NAME`, `TOKEN_SECRET`, `RESPONDERS_JSON` (username → PBKDF2 hash), `ALLOWED_ORIGINS`, `WEATHER_ENABLED`, `ADD_CORS_HEADERS`. Frontend: `VITE_API_URL`.

### Rebuilding the city pack (optional)

```powershell
py pipeline/build_citypack.py
```

Fetches OpenStreetMap data via Overpass and elevation via Open-Meteo (cached in `pipeline/.cache/`), writes `data/citypack/mumbai-pilot/`.

## Testing

```powershell
cd backend; py -m pytest -q                   # 30 tests
cd frontend; npm test                         # 16 tests
py scripts/e2e_journey.py --api http://localhost:8000 --web http://localhost:5173 --credentials backend/.localdata/responder-credentials.txt
```

Results are recorded in [TESTING.md](TESTING.md).

## Deployment

One command deploys backend, frontend, seed data and runs the live end-to-end check (region `ap-south-1`). It works from a fresh clone; frontend dependencies are installed automatically.

**Prerequisites:** Git, Python 3.12+, Node 20+, AWS CLI v2.

**AWS sign-in (once):**

1. In the AWS console, IAM → Users → create `jalrakshak-deployer` with console access and the `AdministratorAccess` policy (the script refuses root credentials).
2. Recommended: Billing → Budgets → *Zero spend budget* with your email.
3. `aws login` and sign in as `jalrakshak-deployer` (or `aws configure` with that user's CLI access key), region `ap-south-1`.
4. `aws sts get-caller-identity` should show `user/jalrakshak-deployer`.

**Deploy:**

```powershell
py -m pip install boto3
py infrastructure/deploy/deploy.py --check    # confirms credentials, creates nothing
py infrastructure/deploy/deploy.py
```

(`python3` instead of `py` on macOS/Linux.) Redeploy from the same machine: the generated secrets and responder password live in `.deploy/`, which is not in the repository. Share the responder password privately.

It needs AWS credentials in your terminal (`aws login` or `aws configure sso` with AWS CLI v2). It creates a private S3 artifact bucket, a CloudFormation stack (DynamoDB, IAM role, Lambda, Function URL, log group, alarm) and an Amplify Hosting app; secrets are generated into `.deploy/` (gitignored). Outputs (URLs) land in `.deploy/outputs.json`.

## Known limitations

- The disruption index uses uncalibrated expert weights; it is not a validated flood probability.
- Rainfall comes from a global weather model and is effectively uniform across the pilot area; zones differ through terrain, history and reports.
- Elevation is Copernicus DEM GLO-90 (90 m) — coarse for street-level drainage.
- Shelters are candidate sites from OpenStreetMap with unknown capacity, not officially designated shelters.
- Travel times use road-class speed assumptions; there is no live traffic. Walking uses the drive network (footpaths are not modelled).
- XGBoost was evaluated and not used: no legitimately labelled street-level flood dataset was available (see docs/architecture.md).
- Historical spot coordinates are approximate (placed from place names in cited press articles).

## Data and licences

Road, place, waterway and facility data © OpenStreetMap contributors (ODbL 1.0). Elevation: Copernicus DEM GLO-90 via Open-Meteo (CC BY 4.0). Rainfall: Open-Meteo (CC BY 4.0, free non-commercial tier). Basemap tiles © OpenStreetMap contributors. Historical spots cite Free Press Journal articles.
