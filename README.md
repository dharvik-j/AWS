<p><img src="frontend/public/brand/nivara-wordmark.svg" alt="NIVARA — Intelligence for safer cities" width="300"></p>

# NIVARA

**Intelligence for safer cities.**

NIVARA helps people make better decisions when flooding disrupts everyday life in a city. It shows which streets are flooding or likely to flood, finds routes around them, and points to nearby places to shelter. The whole system runs on AWS.

**Built for India, piloted in three cities.** You can search any state, district or city in India, see live rainfall there and report flooding. Full flood intelligence — risk zones, road conditions, routes and shelters — runs where NIVARA has built a road network:

| Region | Coverage | What's missing |
|---|---|---|
| Mumbai — Dadar · Sion · Kurla · BKC | Full | Shelters are candidate sites, capacity unknown |
| Chennai — T. Nagar · Guindy · Velachery · Adyar | Partial | No cited flood history yet |
| Bengaluru — Koramangala · HSR Layout · Silk Board · Bellandur | Partial | No cited flood history yet |
| Every other registered place in India | Base map only | No road network: search, rainfall and reports only |

Adding a city is a data job, not a code change: [docs/region-onboarding.md](docs/region-onboarding.md). Full matrix: [docs/coverage-matrix.md](docs/coverage-matrix.md).

Anyone can report waterlogging without an account. Responders check those reports and close roads. A simulator lets you try heavier rain or more closures and see how the scores, routes and shelter list change.

> This is an independent student project for the Techfest IIT Bombay *Campus to Cloud Hackathon sponsored by AWS*. It is not an official warning service and has no link to BMC or any government body. No route or place it shows is guaranteed safe. In an emergency, call 112.

**Setting it up?** Follow [SETUP.md](SETUP.md). **API:** [docs/api.md](docs/api.md).

**Live URL:** _not deployed yet — see [Deployment](#deployment). We'll add it here once the live site passes its checks._

## Why we built it

Urban flooding is a national problem — Mumbai in 2005, Chennai in 2015, Bengaluru in 2022. The same Mumbai streets flood every monsoon; news reports from 2022 to 2025 name Hindmata, Gandhi Market and Sion again and again. A city-wide rain alert doesn't tell you which of those roads to avoid tonight. Reports of flooding are spread across WhatsApp groups, and navigation apps route for speed, not water. We wanted one map that answers three questions: where is it flooding, how do I get around it, and where can I go.

## Features

NIVARA's core idea: it doesn't just show where people reported flooding — it weighs that evidence and shows how it changes the way you should travel.

| Feature | What it does |
|---|---|
| Trust-aware reports | Every report gets a hazard (from the reported depth) and a separate confidence score built from visible factors: checked by a responder or not, other people reporting the same thing, how recent it is, how precisely it's placed, whether it has a description. Reports fade with time and are marked stale; repeat submissions from the same person aren't double-counted. |
| Road intelligence | Each report is linked to the road segments it actually describes (nearest road, never more than 60 m away). Every road has a condition — closed, confirmed deep water, reported and checked, reported and unchecked, or no recent reports — and clicking it shows the reports behind it, their age and confidence. |
| Evidence-aware routing | Shortest-distance, recommended and lowest-disruption routes from A* search. Closed roads and fresh verified deep water are removed; unchecked reports only add a proportional penalty. Each route states what it passes through and whether its information is incomplete, and the recommendation shows exactly what it gains and costs against the shortest route. |
| Responder triage | Unverified reports ranked by an explainable priority (depth, freshness, corroboration, road importance, nearby shelter) with a plain-language reason. Separate stale, verified and rejected lists; every decision is logged with who made it. |
| Flood score | A 0–100 score per zone from rainfall (environmental), low-lying ground and past flooding (susceptibility) and reports (weighted by their evidence). Low / Moderate / High / Critical, with the breakdown, a confidence level and sources. |
| Shelters | Sites ranked by travel time avoiding flooded roads, the site's own flood score and what is known about it. Unknown capacity stays unknown; no site is ever shown as open unless that is confirmed. |
| Situation summary | Reports awaiting a check, verified, stale, closed roads, roads with reports, critical zones and median review time — all computed from stored records, with demo data excluded. |
| India-wide navigation | Search any state, district or city; browse by state and district; use your location. Every place says what NIVARA has for it. Reports, closures and routes stay inside their own region, and routes that would cross regions or leave a road network are refused with a reason. |
| Simulator | Set rainfall, add simulated reports, close roads. Zones, roads, routes and shelters update together, and everything is marked **Simulation**. Nothing is saved. |

How it all works, with every formula: [docs/evidence-and-routing.md](docs/evidence-and-routing.md). What the prototype measures and how a pilot should be evaluated: [docs/impact-measurement.md](docs/impact-measurement.md).

Everything on screen is labelled as live, reported by the public, verified, simulated or demo, old (stale), unavailable, or open data. See [docs/data-provenance.md](docs/data-provenance.md).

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
              Amazon DynamoDB   Region packs +      Open-Meteo API
              (reports, audit,  India registry      (live rainfall per
               closures, cache  bundled in the      0.1° cell, cached
               — per region)    package             15 min)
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
.github/workflows/  CI: backend tests, Lambda package check, frontend lint/type-check/tests/build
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

The generated responder password is written to `backend/.localdata/responder-credentials.txt` (gitignored). Seed the labelled demo reports from the Responder tab → *Reset demo data*.

### Environment variables

See [.env.example](.env.example). Backend: `STORE` (`memory` | `file` | `dynamodb`), `TABLE_NAME`, `TOKEN_SECRET`, `RESPONDERS_JSON` (username → PBKDF2 hash), `ALLOWED_ORIGINS`, `WEATHER_ENABLED`, `ADD_CORS_HEADERS`. Frontend: `VITE_API_URL`.

### Rebuilding region data (optional)

```powershell
py pipeline/build_citypack.py --region chennai-south     # one region (configs in pipeline/regions/)
py pipeline/build_india_registry.py                      # states, districts and cities of India
```

Fetches OpenStreetMap data via Overpass and elevation via Open-Meteo (cached in `pipeline/.cache/`), writes `data/citypack/<region>/` and `data/india/registry.json`. All of it is already in the repository.

## Testing

```powershell
cd backend; py -m pytest -q                   # 60 tests (API, evidence, routing, triage, DynamoDB via moto, frontend contract)
cd frontend; npm test                         # 20 tests
py scripts/e2e_journey.py --api http://localhost:8000 --web http://localhost:5173 --credentials backend/.localdata/responder-credentials.txt
```

Results are recorded in [TESTING.md](TESTING.md).

## Deployment

One command deploys backend, frontend, seed data and runs the live end-to-end check (region `ap-south-1`). It works from a fresh clone; frontend dependencies are installed automatically.

**Prerequisites:** Git, Python 3.12+, Node 20+, AWS CLI v2.

**AWS sign-in (once):**

1. In the AWS console, IAM → Users → create `nivara-deployer` with console access and the `AdministratorAccess` policy (the script refuses root credentials).
2. Recommended: Billing → Budgets → *Zero spend budget* with your email.
3. `aws login` and sign in as `nivara-deployer` (or `aws configure` with that user's CLI access key), region `ap-south-1`.
4. `aws sts get-caller-identity` should show `user/nivara-deployer`.

**Deploy:**

```powershell
py -m pip install boto3
py infrastructure/deploy/deploy.py --check    # confirms credentials, creates nothing
py infrastructure/deploy/deploy.py
```

(`python3` instead of `py` on macOS/Linux.) Redeploy from the same machine: the generated secrets and responder password live in `.deploy/`, which is not in the repository. Share the responder password privately.

It needs AWS credentials in your terminal (`aws login` or `aws configure sso` with AWS CLI v2). It creates a private S3 artifact bucket, a CloudFormation stack (DynamoDB, IAM role, Lambda, Function URL, log group, alarm) and an Amplify Hosting app; secrets are generated into `.deploy/` (gitignored). Outputs (URLs) land in `.deploy/outputs.json`.

## Known limitations

- Only three areas have flood intelligence. Everywhere else in India is search, rainfall and reports.
- Chennai and Bengaluru have no cited flood history yet, so their scores rest on rainfall, terrain and reports only.
- The India registry is built from OpenStreetMap and its state and district boxes are approximate; boundaries are not drawn (official boundaries come from the Survey of India).
- The disruption index uses uncalibrated expert weights; it is not a validated flood probability.
- Rainfall comes from a global weather model and is effectively uniform across each pilot area; zones differ through terrain, history and reports.
- Elevation is Copernicus DEM GLO-90 (90 m) — coarse for street-level drainage.
- Shelters are candidate sites from OpenStreetMap with unknown capacity, not officially designated shelters.
- Travel times use road-class speed assumptions; there is no live traffic. Walking uses the drive network (footpaths are not modelled).
- XGBoost was evaluated and not used: no legitimately labelled street-level flood dataset was available (see docs/architecture.md).
- Historical spot coordinates are approximate (placed from place names in cited press articles).

## Brand assets

| File | Use |
|---|---|
| `frontend/public/brand/nivara-mark.svg` | Mark on its own (also the favicon, `frontend/public/favicon.svg`) |
| `frontend/public/brand/nivara-wordmark.svg` | Mark + NIVARA wordmark + tagline, for slides and the README |
| `frontend/src/components/Brand.tsx` | The same mark and wordmark as React components used in the app |

The mark is a hexagon — the zone shape the map is built on — holding two contour lines for water and terrain and one node for a safe point. Colours: navy `#0b1628`, cyan `#22d3ee`, ice `#e0f2fe`. The wordmark is Inter Bold, uppercase, with wide letter spacing.

## Data and licences

Road, place, waterway and facility data © OpenStreetMap contributors (ODbL 1.0). Elevation: Copernicus DEM GLO-90 via Open-Meteo (CC BY 4.0). Rainfall: Open-Meteo (CC BY 4.0, free non-commercial tier). Basemap tiles © OpenStreetMap contributors. Historical spots cite Free Press Journal articles.
