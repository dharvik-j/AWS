# NIVARA — Project Report

**NIVARA · Intelligence for safer cities.**

Urban flood-disruption decision support for Indian cities.
Campus to Cloud Hackathon sponsored by AWS · Techfest 2026–27, IIT Bombay.
Report date: 30 November 2026 · Software version 2.0.0 (API) · Repository commit series ending `ffc1559`.

> NIVARA is an independent student project. It is not an official warning service and has no link to any municipal corporation, disaster-management authority or government body. No route or place it shows is guaranteed safe. In an emergency, call 112.

<!-- toc -->
## Contents

1. Introduction
2. Problem Statement and Proposed Solution
3. Existing Approaches and Identified Limitations
4. Objectives and Scope
5. System Architecture
6. Technology Stack
7. Geospatial Data Engineering
8. Flood-Risk Intelligence Engine
9. Trust-Aware Incident Intelligence
10. Road-Network and Route Optimization
11. Emergency Shelter Intelligence
12. Interactive Scenario Simulator
13. Database and API Design
14. AWS Cloud Implementation and Deployment
15. Security, Privacy and Reliability
16. Testing and Validation
17. Results and Discussion
18. Innovation and Real-World Impact
19. Limitations
20. Future Scope
21. Conclusion
- References
- Appendix A. Implementation status
<!-- /toc -->

<!-- body -->

# 1. Introduction

## 1.1 Background

Urban flooding in India is a recurring event rather than a rare one. Mumbai's July 2005 flood, Chennai's December 2015 flood and Bengaluru's September 2022 flooding each brought large parts of a major city to a standstill. Between such events, ordinary monsoon spells still flood the same low-lying streets year after year. In Mumbai, reporting in the Free Press Journal between 2022 and 2025 names Hindmata, Gandhi Market (King's Circle), Sion and the rail corridor between Sion and Kurla as repeat waterlogging spots [R12–R14].

## 1.2 Why localized information matters

Most of the damage to daily life during urban flooding is local. A city can receive heavy rain while most of its streets stay passable. Meanwhile a single underpass or junction fills with knee-deep water and cuts off a neighbourhood. A citywide rainfall alert tells a resident that it is raining heavily. It does not tell them which road between their home and their destination is under water, or what to do instead.

## 1.3 Problems faced by citizens

During a flooding event, a person trying to move through the city faces three practical questions:

1. Where is it flooding now, or likely to flood soon?
2. How can I get to where I am going without driving or walking into water?
3. If I need to stop, where is the nearest place I can actually reach?

In our experience, the information needed to answer these questions is scattered. It sits in weather forecasts, in messages forwarded across WhatsApp groups and in navigation apps that optimise for travel time. Knowledge of which streets flood repeatedly lives mostly in people's memories and in old news articles. None of these sources says how much a given report can be trusted, or how old it is.

## 1.4 Motivation

We built NIVARA to put these pieces into one workflow. Citizens report water on a road without needing an account. The system weighs each report by its evidence and links it to the road it describes. It then uses that evidence, together with rainfall and terrain, to change the routes and shelter suggestions people see. Responders review reports, close roads and see a prioritised queue. Everything shown carries a label that says where it came from: live, reported, verified, simulated, demonstration or stale.

## 1.5 Objectives

- Show localized flood disruption as an explainable score for small map zones and as a condition for individual road segments.
- Treat citizen reports as evidence with measurable confidence, not as facts.
- Plan routes that avoid closed or confirmed-flooded roads and explain the trade-off against the shortest route.
- Rank nearby candidate shelter sites by reachability and flood exposure, without inventing capacity.
- Let responders verify reports, close roads and run what-if scenarios without touching live data.
- Run the system on AWS serverless services and make the architecture extensible to many Indian cities.

## 1.6 Scope

The software covers India in three tiers:

- **National level:** every state and Union Territory, district and city can be searched. Any point in India shows live rainfall and accepts reports.
- **Operational regions:** full flood intelligence (zones, road conditions, routing, shelters, simulation) exists for three pilot areas in Mumbai, Chennai and Bengaluru.
- **Validation:** the risk weights have not been calibrated against observed floods in any city.

The AWS deployment is fully scripted, but at the time of writing it has not been executed.

# 2. Problem Statement and Proposed Solution

## 2.1 Problem statement

During urban flooding, people in Indian cities lack a single, trustworthy source that tells them which specific roads are disrupted, how to travel around them and where they can go. Responders also lack a way to collect citizen observations in a structured form and to decide which to check first.

## 2.2 Target users

| User | What they need | What NIVARA gives them |
|---|---|---|
| Citizen | A quick view of nearby flooding; a way to report water; a route and a place to go | Map of zone scores and road conditions; anonymous report form; three route options; ranked candidate sites |
| Responder (municipal staff, volunteer coordinator) | A queue of unverified reports in priority order; tools to verify, reject and close roads | Signed-in responder console with priority reasons, evidence and review history; road closures; demo reset |
| Planner or trainer | A way to see how a heavier storm or more closures would change the picture | Scenario simulator that recomputes zones, routes and shelters without saving anything |

*Table 1. Target users and their requirements.*

## 2.3 Citizen requirements

- Report without creating an account or giving a phone number.
- See whether a report has been checked.
- See how old the information is.
- Get routes that explain why they differ from the shortest path.
- Never be told a place is safe, open or has space when that is not known.

## 2.4 Responder requirements

- Authenticate before changing anything.
- See unverified reports ranked by urgency, with the reason.
- Record verify, reject and close decisions with who made them.
- Keep demonstration data separate from real reports.

## 2.5 Proposed approach

NIVARA connects four kinds of information that are usually separate:

- **Static geography:** road network, terrain, waterways and past flooding spots.
- **Live rainfall.**
- **Community reports.**
- **Responder decisions.**

These feed one risk computation. Its output is shared by the map, the router, the shelter ranker and the responder queue, so every part of the interface reflects the same evidence.

The design rests on three principles:

1. **Evidence is weighed, not counted.** Each report has a hazard (from its depth) and a separate confidence (from verification, corroboration, freshness, location precision and detail).
2. **Only a responder can close a road.** An unverified report can make a road more expensive for the router but never removes it from the network.
3. **Provenance is always visible.** Every value returned by the API carries a provenance class, and the interface shows it.

## 2.6 Expected practical benefits

In a city where NIVARA has a road network, a resident would see where water has been reported and how trustworthy each report is. They would get a route that avoids confirmed deep water, with the cost of the detour stated, and a short list of reachable candidate sites. A responder would get a ranked queue instead of an unstructured message stream. These are expected benefits of the design. They have not been measured in a field pilot (see Chapter 17).

# 3. Existing Approaches and Identified Limitations

We did not run a formal market survey. The comparison below is by category of tool, based on our own use of such tools and on their public documentation. It does not claim that no product offers a given capability. Several commercial and government tools offer parts of this workflow.

| Category | What it does well | Limitation for street-level flood decisions |
|---|---|---|
| Weather apps and forecasts | Rainfall forecasts and warnings over districts or grid cells | Resolution is coarser than a street; rain says little about which road holds water |
| General navigation apps | Fast routing, live traffic, some user-reported road hazards | Optimise for travel time; flood reports, where supported, are not weighted by confidence or depth, and the detour trade-off is not explained |
| Community messaging (e.g. neighbourhood groups) | Very fast, local, photographic | Unstructured, unlocated, undated once forwarded; no verification; no link to routing |
| GIS and flood-model platforms | Detailed hazard maps for planning | Built for analysts; often static or event-specific; not a citizen workflow |
| Shelter or relief-centre lists | Official addresses | Not linked to reachability on a flooded road network; often unavailable as open data |

*Table 2. Existing approaches by category.*

The gap NIVARA addresses is the connection between these pieces. A report becomes evidence with a confidence score. Evidence changes a specific road's condition, which changes a route and a shelter ranking. The whole chain is explained to the user. NIVARA does not replace forecasts, navigation apps or official warnings. In an emergency, official instructions take precedence, and the application says so on every route.

# 4. Objectives and Scope

## 4.1 Primary objectives (implemented)

- Explainable zone flood-disruption score (0–100) from rainfall, terrain, flood history and reports.
- Trust-aware incident pipeline: submission, evidence assessment, responder verification, audit log.
- Evidence-aware routing with three strategies and a stated trade-off.
- Shelter ranking that keeps unknown information unknown.
- Scenario simulator that never persists data.
- Multi-region architecture: national registry, three operational regions, isolated data per region.

## 4.2 Secondary objectives (implemented)

- Responder triage queue with explainable priority.
- Situation summary computed from stored records, excluding demonstration data.
- One-command AWS deployment with a live end-to-end check.

## 4.3 Functional requirements

| ID | Requirement | Status |
|---|---|---|
| F1 | Anonymous report submission with depth and category | Implemented |
| F2 | Responder sign-in; verify or reject a report once | Implemented |
| F3 | Road closures by responders | Implemented |
| F4 | Zone scores with factor breakdown and confidence | Implemented |
| F5 | Road condition per segment with linked reports | Implemented |
| F6 | Three route strategies with comparison and explanation | Implemented |
| F7 | Shelter ranking with reasons and exclusions | Implemented |
| F8 | Scenario simulation of rainfall, reports and closures | Implemented |
| F9 | Search for any state, district or city in India | Implemented |
| F10 | Live rainfall at any coordinate in India | Implemented |
| F11 | Region coverage classification | Implemented |
| F12 | Public live deployment on AWS | Configured, not executed |

*Table 3. Functional requirements and their status.*

## 4.4 Non-functional requirements

- **Explainability:** every score is returned with its parts.
- **Honesty of provenance:** failed live data is reported as STALE or UNAVAILABLE, never silently replaced with simulated data.
- **Low idle cost:** no servers run when nobody uses the app.
- **Isolation:** one region's reports, closures and routes never affect another's.
- **Mobile use:** the layout works at 375 px width.

## 4.5 Geographic scope

| Level | Coverage |
|---|---|
| National registry | 36 states/UTs, 787 districts, 498 cities (search, rainfall, reports) |
| Operational, Full | Mumbai — Dadar · Sion · Kurla · BKC |
| Operational, Partial | Chennai — T. Nagar · Guindy · Velachery · Adyar; Bengaluru — Koramangala · HSR Layout · Silk Board · Bellandur |

*Table 4. Geographic scope at the time of writing.*

## 4.6 Technical scope

The project includes:

- The web application.
- A Python API that runs both locally and on AWS Lambda.
- Three storage back ends (memory, file, DynamoDB).
- The data pipeline that builds region packs and the national registry.
- An AWS CloudFormation template and deployment script.
- Automated tests.

There is no native mobile app, no SMS or push alerting, and no machine-learning model in production.

## 4.7 Current limitations (summary)

Flood intelligence exists in three areas only, and the weights are uncalibrated. Shelters are unverified candidates, and the AWS deployment has not been executed. Chapter 19 gives the full list.

# 5. System Architecture

## 5.1 Overview

NIVARA is a single-page web application backed by one stateless API function. It has one database table plus read-only geographic data packaged with the function. Figure 1 shows the components and Figure 2 shows how data moves between them.

![Figure 1. System architecture.](figures/diagrams/d1-system-architecture.png)

*Figure 1. System architecture. Dark: user device. Blue: AWS services (configured, not yet deployed). Sand: data bundled with the function. Dashed green: external open data.*

```mermaid
flowchart LR
  UI["Browser: React SPA"] -- "static files" --> AMP["AWS Amplify Hosting"]
  UI -- "JSON / HTTPS" --> URL["Lambda Function URL"] --> LAMBDA["AWS Lambda nivara-api"]
  UI -- "tiles" --> OSMT["OpenStreetMap tiles"]
  LAMBDA --> DDB[("Amazon DynamoDB")]
  LAMBDA -.-> CW["Amazon CloudWatch"]
  LAMBDA --> PACKS["Region packs x3"]
  LAMBDA --> REG["India registry"]
  LAMBDA -- "cached 15 min" --> OM["Open-Meteo"]
```

## 5.2 Frontend architecture

The frontend is a React 19 single-page application written in TypeScript and built with Vite. Application state lives in one provider (`AppStateProvider`). It holds:

- The selected region or place.
- Live data for that region: zones, reports and insights.
- The scenario being simulated.
- The route request and result, and the shelter request and result.
- The responder session.

Requests are keyed by region and scenario, so when the region changes, earlier responses are discarded and aborted.

The map uses Leaflet through react-leaflet. All vector layers share one canvas renderer, which keeps more than 15,000 road segments interactive. The map component is loaded lazily, so the first screen appears before the mapping library arrives.

## 5.3 Backend architecture

The backend is written using only the Python standard library. A small router (`app/api/http.py`) maps method and path patterns to handlers and validates bodies. It returns a uniform error envelope with a request id. The same router serves:

- the Lambda handler (`app/handler.py`), which converts Function URL events; and
- a local `http.server` (`app/local_server.py`) for development.

The domain modules are:

| Module | Responsibility |
|---|---|
| `app/risk/evidence.py` | Hazard, freshness, corroboration, road association and confidence for each report |
| `app/risk/engine.py` | Zone score, segment risk, road condition, blocked segments |
| `app/routing/router.py` | A* search, strategies, comparison and explanation |
| `app/shelters/ranking.py` | One-to-all Dijkstra and shelter scoring |
| `app/services/triage.py` | Responder priority and situation figures |
| `app/services/state.py` | Assembles live or simulated inputs into one risk state per region |
| `app/services/store.py` | Memory, file and DynamoDB stores behind one interface |
| `app/data/loader.py`, `app/data/india.py` | Region packs and national registry |
| `app/services/coverage.py` | Coverage classes computed from available data |

*Table 5. Backend modules.*

## 5.4 Database architecture

One DynamoDB table with a string partition key `PK`, string sort key `SK` and a TTL attribute `ttl` stores all mutable data. Access is key-based only: there are no scans and no secondary indexes. Chapter 13 gives the item layout.

## 5.5 Geographic data architecture

Geographic data is read-only at run time and comes in two forms:

- **Region pack** (one per operational region): road graph, hexagonal zones, waterways, places, candidate shelters and optional cited flood history.
- **National registry:** states, districts and cities with identifiers, centres and approximate bounding boxes.

Both are built offline by the pipeline scripts and bundled into the Lambda package. Packs are loaded lazily, once per container, with an LRU cache of eight regions.

## 5.6 API communication

The frontend calls the API over HTTPS with JSON bodies. National endpoints take no region. Regional endpoints take `?region=<id>` or a `region` field in the body, and default to `mumbai-pilot` for backward compatibility. Responder actions carry a bearer token.

## 5.7 Data ingestion

- **Rainfall** is fetched on demand from Open-Meteo and cached for 15 minutes per 0.1° grid cell.
- **Reports** arrive through the API.
- **Map data** is ingested only when the pipeline is run (Chapter 7).

## 5.8 Intelligence and processing pipeline

![Figure 2. Data flow from inputs to decisions.](figures/diagrams/d2-data-flow.png)

*Figure 2. Data flow from inputs to decisions. One risk state per request feeds the map, the router, the shelter ranker and the triage queue.*

```mermaid
flowchart TB
  R["Citizen report"] --> V["Validation"] --> S[("DynamoDB INC#region")] --> E["Evidence assessment"]
  W["Open-Meteo rainfall"] --> K["Risk engine weights_v2"]
  P["Region pack"] --> K
  E --> K --> G["Segment risk, road condition, blocked sets"]
  E --> T["Responder triage"]
  C["Responder closures"] --> G
  G --> A["A* router"]
  G --> SH["Shelter ranking"]
  A --> UI["Map and panels"]
  SH --> UI
  T --> UI
```

For each request, `app/services/state.py` loads the region pack and that region's reports from the last 48 hours. It adds the region's closures and the cached rainfall, then calls `engine.compute`. The resulting `RiskState` holds:

- zone scores;
- per-segment risk ρ and road condition codes;
- blocked segment sets per travel mode;
- the evidence for each report.

The router, the shelter ranker and the triage queue all read from this one object. A simulation request builds the same object from scenario inputs instead of live ones.

# 6. Technology Stack

Only technologies that are used in the code are listed. FastAPI, Pydantic, API Gateway, Cognito, EventBridge and XGBoost were considered and not used; the reasons are given in Section 6.5.

| Layer | Technology | Where it is used | Why it was chosen |
|---|---|---|---|
| Frontend | React 19 | All UI components in `frontend/src` | Component model, large ecosystem, team familiarity |
| Frontend | TypeScript 7 | Entire frontend; API types in `types/api.ts` | Catches contract mismatches with the API at build time |
| Frontend | Vite 8 | Dev server and production build | Fast builds; simple static output for Amplify |
| Frontend | Tailwind CSS 4 | Styling via utility classes | Consistent spacing and colour without a component library |
| Frontend | Leaflet 1.9 + react-leaflet 5 | `frontend/src/map` | Open-source, no API key, canvas rendering for thousands of segments |
| Frontend | lucide-react | Icons | Small, tree-shaken icon set |
| Frontend testing | Vitest, Testing Library, jsdom, oxlint | `frontend/src/test` | Unit tests of components and API client; linting |
| Backend | Python 3.12, standard library only | `backend/app` | No native wheels to cross-compile for Lambda arm64 from Windows; small package |
| Backend | boto3 (provided by the Lambda runtime) | `DynamoStore`, deployment script | Official AWS SDK |
| Backend testing | pytest, moto | `backend/tests` | Unit and API tests; DynamoDB behaviour without an AWS account |
| Database | Amazon DynamoDB | Reports, audit, closures, rain cache, rate limits | Key-value access, on-demand scaling path, TTL expiry |
| Compute | AWS Lambda + Function URL | The whole API | Bursty monsoon traffic; no idle servers; HTTPS and CORS built in |
| Hosting | AWS Amplify Hosting | Static frontend | Managed static hosting with HTTPS |
| Infrastructure | AWS CloudFormation | `infrastructure/template.yaml` | Repeatable, reviewable infrastructure |
| Storage | Amazon S3 | Lambda code package | Private artifact store for deployments |
| Monitoring | Amazon CloudWatch Logs and Alarms | Function logs, error alarm | Built-in integration with Lambda |
| Geospatial data | OpenStreetMap via Overpass API | Pipeline | Open road, waterway, place and facility data for India |
| Geospatial data | Copernicus DEM GLO-90 via Open-Meteo Elevation API | Pipeline | Free global elevation without bulk downloads |
| Weather | Open-Meteo Forecast API | `app/services/weather.py` | Free, keyless hourly precipitation for any coordinate |
| Formats | GeoJSON, JSON | Region packs, map layers | Native to Leaflet and to the browser |
| Algorithms | A*, Dijkstra, Kosaraju SCC, axial hex grid | Router, shelter ranker, pipeline | Standard, verifiable graph algorithms implemented directly |

*Table 6. Technology stack as implemented.*

## 6.1 How the parts interact

The browser loads the static build from Amplify, or from Vite locally. It calls the API for all computed data and fetches map geometry (`zones.geojson`, `roads.geojson`) as static files that are copied from the region packs at build time. Basemap tiles come directly from OpenStreetMap. The API reads packs from its own package, reads and writes DynamoDB, and calls Open-Meteo.

## 6.2 Why the standard library for the backend

We wanted a backend that runs identically on a laptop and in Lambda, packages in seconds and has nothing to compile. The API surface is small, so a hand-written router and validator (about 260 lines) was simpler than adapting a framework to Function URL events. The trade-off is that we wrote our own request validation instead of using Pydantic models.

## 6.3 Why Leaflet rather than vector-tile libraries

Leaflet needs no access token and renders our own GeoJSON directly. With a shared canvas renderer it handles the 15,514-segment Chennai network. Vector-tile libraries would have needed a tile pipeline or a commercial key.

## 6.4 Why A* and Dijkstra implemented directly

Road graphs here have at most about 12,000 nodes. A binary-heap A* in pure Python answers in well under a second on this size (measured informally during development, not benchmarked). Implementing it directly lets the cost function include flood risk and evidence without fighting a library's edge-weight model.

## 6.5 Technologies considered and not used

| Considered | Decision | Reason |
|---|---|---|
| FastAPI + Mangum, Pydantic | Not used | Native wheels and an adapter layer for little benefit at this API size |
| API Gateway HTTP API | Not used | Function URL gives HTTPS and CORS with fewer parts; API Gateway remains an upgrade path for throttling and JWT authorisers |
| Amazon Cognito | Not used | Few, admin-created responder accounts; in-Lambda PBKDF2 and HMAC tokens avoid a browser SDK |
| EventBridge Scheduler for rainfall | Not used | Lazy 15-minute cache avoids idle invocations |
| XGBoost or another ML model | Not used | No legitimately labelled street-level flood dataset; see Section 8.8 |

*Table 7. Technologies considered and not used.*

# 7. Geospatial Data Engineering

## 7.1 Geographic hierarchy

NIVARA organises India into three levels (Figure 3).

![Figure 3. Geographic hierarchy.](figures/diagrams/d5-geo-hierarchy.png)

*Figure 3. Geographic hierarchy: national registry, base places and operational region packs.*

```mermaid
flowchart TB
  IN["India"] --> ST["36 states and UTs"]
  ST --> DI["787 districts"]
  ST --> CI["498 cities"]
  CI --> BP["Base place: BASE_MAP_ONLY"]
  CI --> OR["Operational region pack"]
  OR --> Z["300 m hex zones"]
  OR --> RG["Road graph"]
  OR --> SHL["Candidate shelters"]
  OR --> HS["Cited flood history (Mumbai only)"]
```

1. **National registry** (`data/india/registry.json`). Built by `pipeline/build_india_registry.py` from OpenStreetMap through the Overpass API. It contains 36 states and Union Territories (28 states, 8 UTs) with their ISO 3166-2 codes as used in OSM (for example `IN-TS` for Telangana), plus 787 districts and 498 cities. Each entry has a stable identifier, a centre point and, for states and districts, a bounding box.
2. **Base places.** Any registered city, or a state where no city is within 40 km. Identifiers look like `city:osm-n245589078` or `state:IN-TS`. A base place has live rainfall and accepts reports, but has no road network.
3. **Operational regions** (`data/citypack/<region id>/`). These have a full road graph and everything built on it.

## 7.2 Assigning districts and cities to states

A first version assigned each city to the smallest state bounding box that contained it. Testing showed this was wrong near borders: it placed Coimbatore in Kerala, because Kerala's narrow diagonal box contains Coimbatore while Tamil Nadu's box is larger. The final version asks Overpass which state boundary contains each city node, and each district's admin-centre or label node (`is_in`). All 498 cities and 769 of 787 districts are placed this way. The remaining 18 districts have no centre node and fall back to the bounding-box rule.

At run time, a point is assigned to a state by taking the nearest registered city or district among the states whose boxes contain the point.

## 7.3 Boundaries and coordinates

All coordinates are WGS84 latitude and longitude. NIVARA does not draw state or national boundaries. India's official boundaries are published by the Survey of India, and open datasets show de facto lines that may differ. Boxes are used only to navigate the map and to make the approximate state guess described above. A point is accepted as being in India if it lies in the box 6.4–37.6° N, 68.0–97.5° E. This is deliberately generous, and it is documented as a validation check, not a boundary.

## 7.4 Region packs

Each operational region is defined by a configuration file in `pipeline/regions/` (identifier, name, city, district, state code, bounding box, hexagon size and an optional history file). It is built with `py pipeline/build_citypack.py --region <id>`. The build:

1. **Fetches from Overpass** the drivable OSM ways (motorway to living street, with their links), waterways, named places, schools, colleges, community centres, stations and hospitals inside the box. Responses are cached in `pipeline/.cache/<region>/`, and failed requests are retried with backoff.
2. **Builds the graph.** Ways are split into segments at intersections. The largest connected component is kept, and drive connectivity is restricted to the strongly connected component (Kosaraju's algorithm), so every drivable node can reach every other while respecting one-way streets. Each segment stores length, road class, name, one-way flag, speed, and underpass and bridge flags. Speed is taken from the OSM `maxspeed` tag when it parses. Otherwise a class default is used: motorway 45, trunk 35, primary 30, secondary 25, tertiary 20, unclassified and residential 15, living street 10 km/h. Walking uses 4.5 km/h.
3. **Creates zones.** The box is tiled with pointy-top hexagons of 300 m circumradius (about 520 m across flats) on an axial grid. Only hexagons containing road nodes are kept.
4. **Samples terrain.** Seven elevation points per zone are taken from the Copernicus GLO-90 digital elevation model through the Open-Meteo Elevation API, giving mean, minimum, slope and relative elevation (TPI: zone mean minus the mean of its neighbours).
5. **Computes susceptibility** for each zone (Section 8.3).
6. **Adds history.** If a history file is configured, every cited spot is assigned to its zone. A zone containing a spot gets history 1.0, and a neighbouring zone gets 0.5.
7. **Lists shelters.** Schools, colleges and community centres become candidate shelters with unknown capacity and accessibility, marked as unverified.

| Region | Box (N, E) | Road segments | Nodes | Zones | Candidate sites | History spots | Snapshot |
|---|---|---|---|---|---|---|---|
| `mumbai-pilot` | 19.005–19.075, 72.835–72.895 | 9,264 | 7,205 | 210 | 52 | 5 | 28 Nov 2026 |
| `chennai-south` | 12.975–13.055, 80.200–80.265 | 15,514 | 12,050 | 281 | 89 | 0 | 30 Nov 2026 |
| `bengaluru-southeast` | 12.900–12.960, 77.610–77.690 | 12,497 | 9,685 | 208 | 69 | 0 | 30 Nov 2026 |

*Table 8. Region packs as built (counts read from each pack's `config.json`).*

## 7.5 Coverage classification

`app/services/coverage.py` computes a class for each region from the layers actually present in its pack. Classes are labels of data availability, never of safety.

| Class | Rule | Regions |
|---|---|---|
| FULL | Road network, zones, live weather, cited history and candidate shelters present | Mumbai |
| PARTIAL | Road network and zones present; something missing (listed) | Chennai, Bengaluru (no cited history) |
| BASE_MAP_ONLY | Registered place without a road network | All other registered places |
| DEMONSTRATION | Simulated data (used inside the simulator) | Scenario outputs |
| UNAVAILABLE | Pack could not be loaded | None at present |

*Table 9. Coverage classes.*

## 7.6 Region isolation and loading

Every regional API call names one region. Packs are loaded lazily and cached per container, and graphs are never merged. Reports, closures and rate limits are stored under region-specific keys (Chapter 13). A route request must have both ends inside the selected region's network; otherwise it is refused with a specific error (Section 10.7).

![Figure 4. National view.](figures/fig01-national-view.jpg)

*Figure 4. National view of the running application: the three operational regions as markers, their coverage classes and the national registry counts.*

![Figure 5. Location search.](figures/fig02-location-search.jpg)

*Figure 5. Location search for "Chennai": the operational region is ranked first, then the city and the district, each labelled with its state.*

![Figure 6. A base-map-only place.](figures/fig03-base-map-place.jpg)

*Figure 6. Hyderabad, a base-map-only place: live rainfall and reports are available; the panel states that there is no road network, so no zones, routes or shelters.*

![Figure 7. Chennai region.](figures/fig11-chennai-region.jpg)

*Figure 7. The Chennai region loaded on its own road network (15,514 segments, 281 zones).*

## 7.7 Data sources and licences

| Data | Source | Licence / terms | Use |
|---|---|---|---|
| Roads, waterways, places, facilities, administrative areas | OpenStreetMap contributors via Overpass API | ODbL 1.0, attribution required | Graph, zones, shelters, registry |
| Elevation | Copernicus DEM GLO-90 via Open-Meteo Elevation API | CC BY 4.0 (Open-Meteo); Copernicus attribution | Terrain susceptibility |
| Rainfall | Open-Meteo Forecast API | CC BY 4.0; free for non-commercial use under 10,000 calls/day | Live rainfall |
| Basemap | OpenStreetMap standard tiles | OSM tile usage policy; attribution | Visual context |
| Flood history (Mumbai) | Free Press Journal articles, 2022–2025 | Facts with citation | History factor |

*Table 10. External data sources.*

## 7.8 Validation of datasets

- The pipeline prints counts for each layer, and the backend tests check that every region pack loads.
- The tests check that a route can be planned inside every region and that shelters lie inside (or within 0.005° of) their region's box.
- The registry tests check that all 36 states and UTs are present and that search places eight major cities in the correct state.
- Historical spot coordinates are approximate: they were placed from place names in the cited articles.

# 8. Flood-Risk Intelligence Engine

## 8.1 Nature of the score

The zone score is a deterministic, rule-based **disruption index** from 0 to 100 (weights version `weights_v2`). It is not a probability of flooding, and it has not been calibrated against observed floods. Every zone response includes the points from each factor, any override applied, and a confidence level with reasons.

## 8.2 Rainfall input

Rainfall comes from the Open-Meteo forecast API, which gives hourly precipitation at the region centre or at the requested point, rounded to a 0.1° cell. From it we take the last hour (r1), the last three hours (r3) and the last 24 hours (r24). The rain hazard R is:

```
R = clamp01( max( r1 / 50,  r3 / 150,  r24 / 204.5 ) )
```

- 50 mm/h is the storm-drain design intensity widely reported for Mumbai, and 150 mm is three hours at that intensity.
- 204.5 mm in 24 hours is the India Meteorological Department's "extremely heavy" threshold.
- If rainfall is UNAVAILABLE, or STALE for more than six hours, R = 0 and the zone confidence drops to LOW.

## 8.3 Terrain susceptibility

Each zone's susceptibility S (0–1) is computed in the pipeline from four factors:

```
low_rel    = clamp01( -TPI / 3 )             lower than neighbours, metres
low_abs    = clamp01( (12 - mean_elev) / 12 )  low absolute elevation
flat       = clamp01( 1 - slope_deg / 3 )
near_water = clamp01( 1 - dist_to_waterway / 600 )

S = 0.45 low_rel + 0.25 low_abs + 0.15 flat + 0.15 near_water
```

## 8.4 Zone score

```
gate    = min(1, R / 0.3)                      terrain and history count only when it rains
C       = 1 - exp( - Σ w_i )                   community evidence, saturating
w_i     = trust_i × (severity_i / 4) × freshness_i      (neighbouring zones receive 0.4 w_i)

rain    = 35 × R × (0.4 + 0.6 S)
terrain = 15 × S × gate
history = 15 × H × gate
reports = 35 × C

score   = min(100, rain + terrain + history + reports)
```

Three overrides then apply:

- A fresh verified report of waist-deep water or worse raises the score to at least 80.
- A fresh verified knee-deep report raises it to at least 60.
- Two or more corroborating unverified reports of knee-deep water or worse within two hours raise it to at least 55.

Each override is named in the response.

| Level | Score |
|---|---|
| Low | 0–24 |
| Moderate | 25–49 |
| High | 50–74 |
| Critical | 75–100 |

*Table 11. Score classification.*

## 8.5 Confidence of a zone score

A zone's confidence is:

- **LOW** if rainfall is not current, or if a single unverified report produces most of the score;
- **HIGH** if there is a verified report, or two or more reports in or near the zone;
- **MEDIUM** otherwise, when the score rests on rain and terrain only.

The reasons are returned as plain sentences.

## 8.6 Segment risk and road condition

Each road segment's risk ρ (0–1) starts as the highest score of the zones it crosses, divided by 100. For each report linked to the segment (Section 9.6), ρ is raised to at least the report's influence:

```
influence = hazard × trust × freshness
trust     = 1                          if verified
          = 0.25 + 0.75 × confidence   otherwise
```

Underpasses add 0.25 R, and bridges and flyovers are multiplied by 0.3. Each segment also gets a condition code, from strongest to weakest:

| Code | Condition | Rule | Effect on routing |
|---|---|---|---|
| 4 | Closed | Responder closure | Removed for every strategy |
| 3 | Confirmed deep water | Fresh verified report, knee-deep or worse | Removed for driving (recommended and lowest-disruption); waist-deep or worse also for walking |
| 2 | Flooding reported, checked | Verified report (shallower or stale) | Raises ρ |
| 1 | Flooding reported, unchecked | Unverified report | Raises ρ in proportion to trust |
| 0 | No recent reports | — | Zone risk only |

*Table 12. Road condition codes.*

## 8.7 Deterministic results, simulations and observations

The engine distinguishes four kinds of output, and the API labels each one:

- **Verified observations:** responder-checked reports, labelled VERIFIED.
- **Community observations:** unchecked reports, labelled COMMUNITY_REPORTED.
- **Deterministic computations from live inputs:** zone scores, labelled LIVE.
- **Simulated outputs:** scenario results and demonstration data, labelled SIMULATED, with a `demonstration` flag for demo data.

## 8.8 Machine learning

No machine-learning model is implemented. We evaluated XGBoost and decided not to use it. Training needs labelled examples of street-level flooding with timestamps. No such open dataset exists for our pilot areas. Labels made from our own rules would only teach a model to copy the rules, and a handful of press-reported spots is too few to train or validate anything. The system does create the data a future model would need: every verified report is stored with time, location, depth, zone and reviewer decision.

![Figure 8. Mumbai live overview.](figures/fig04-mumbai-overview.jpg)

*Figure 8. Mumbai live overview with the situation summary, rainfall and zones to watch. The two flagged zones are raised by the six labelled demonstration reports.*

![Figure 9. Zone detail.](figures/fig05-zone-detail.jpg)

*Figure 9. Zone detail ("Why this score") for Parel: factor points, the override that raised it to 80, the confidence reasons, terrain values and the cited history spot nearby.*

# 9. Trust-Aware Incident Intelligence

## 9.1 Citizen reporting

A report needs a location, a depth (1 ankle-deep, 2 knee-deep, 3 waist-deep, 4 above waist or vehicles stalled) and a category (waterlogging, drain overflow, road impassable, people stranded, other). A description of up to 280 characters is optional. No account, name or phone number is collected.

The API validates the request:

- unknown fields and invalid ranges are rejected;
- the point must be in India;
- a hidden honeypot field filters simple bots;
- submissions are limited to six per client per ten-minute window.

Inside an operational region, the point must be within 300 m of a mapped road. Outside one, the report is stored under the base place and the response says it cannot affect routes.

![Figure 10. Report form.](figures/fig06-report-form.jpg)

*Figure 10. Report form with a location picked on the Mumbai map and "Knee-deep" selected. Captured before submission.*

## 9.2 Incident data model

```json
{
  "id": "mumbai-pilot~1796050617364bc86cb",
  "regionId": "mumbai-pilot", "place": null,
  "lat": 19.04352, "lon": 72.86185,
  "zoneId": "Z097", "severity": 2, "severityLabel": "Knee-deep",
  "category": "WATERLOGGING", "description": "Water above knee near the bus stop",
  "status": "UNVERIFIED", "source": "COMMUNITY",
  "createdAt": "2026-11-30T15:10:17Z", "updatedAt": "2026-11-30T15:10:17Z",
  "provenance": { "class": "COMMUNITY_REPORTED", "source": "Citizen report, not yet verified" },
  "evidence": { "hazard": 0.6, "freshness": 0.98, "stale": false, "confidence": 0.36,
                "level": "LOW", "corroborating": 0, "segments": [4021, 4022] }
}
```

The stored item has the fields above except `severityLabel`, `provenance` and `evidence`, which are added when the report is returned; evidence values shown are illustrative of the shape. The identifier begins with the region, followed by a 13-digit millisecond timestamp and random hex, so identifiers sort by time within a region. The hashed client key used for rate limiting and corroboration is stored but never returned by the API.

## 9.3 Verification workflow

![Figure 11. Report lifecycle.](figures/diagrams/d3-report-lifecycle.png)

*Figure 11. Lifecycle of a report.*

```mermaid
stateDiagram-v2
  [*] --> UNVERIFIED: POST /incidents
  UNVERIFIED --> VERIFIED: responder verifies
  UNVERIFIED --> REJECTED: responder rejects
  UNVERIFIED --> Stale: freshness < 0.25
  VERIFIED --> Stale: freshness < 0.25
  Stale --> Ignored: age > 24 h
  REJECTED --> Ignored: excluded from risk
  Ignored --> [*]: DynamoDB TTL after 30 days
```

A signed-in responder can verify or reject an unverified report once, with an optional note. The status change is a conditional write, so a second review returns HTTP 409. Every decision writes an audit entry (`AUDIT#<id>`) with the responder's username and time. Rejected reports are hidden from the map and ignored by the risk engine.

## 9.4 Freshness

```
half_life = base × (1 + 0.25 (depth - 1)) × (1 + 0.25 min(corroborating, 2)) × category_factor
base      = 6 h if verified, 3 h otherwise;  category_factor = 0.75 for drain overflow, else 1
freshness = 0.5 ^ (age_hours / half_life)
```

A report is stale when freshness falls below 0.25 (older than two half-lives). A stale verified report no longer blocks a road. After 24 hours a report is ignored entirely.

## 9.5 Corroboration and duplicates

Two reports describe the same situation when all of these hold:

- they are within 150 m and three hours of each other;
- their categories are compatible (waterlogging, road impassable, drain overflow);
- their depths differ by at most one step.

Corroborating reporters are counted as distinct people, identified by a daily-rotating salted hash of the client address. Repeat submissions from the same person are counted as duplicates and add nothing.

## 9.6 Road-segment association

A report is linked to the nearest road segment and to any other segment within 15 m of that distance. It is never linked to anything more than 60 m away. A report beside one road affects that road. A report at a junction may affect the roads meeting there.

## 9.7 Confidence

| Factor | Points |
|---|---|
| Verified by a responder | 0.55 |
| Unverified public report | 0.15 |
| Each distinct corroborating reporter (max 2) | +0.12 |
| Freshness | up to 0.10 × freshness |
| Location within 25 m / 60 m of a mapped road | 0.06 / 0.03 |
| Includes a description | 0.05 |

*Table 13. Confidence factors.*

Confidence is HIGH at 0.7 or above, MEDIUM at 0.4 or above, and LOW otherwise. It is a measure of how far the information can be trusted, not a probability that flooding exists. The factors are shown to responders with their points.

## 9.8 Responder prioritisation

Unverified reports are ranked by an additive priority score of up to 95 points:

```
priority = 35 × severity/4  +  20 × freshness  +  15 × min(1, corroborating/2)
         + road importance (15 trunk/primary/secondary, 10 tertiary, 6 rank-4, 3 other)
         + 10 if a candidate shelter is within 300 m
```

The score is banded HIGH (60 or more), MEDIUM (35 or more) or LOW, and comes with a one-sentence reason. The queue also lists stale, verified and rejected reports separately. Figure 12 shows the console.

![Figure 12. Responder console.](figures/fig10-responder-console.jpg)

*Figure 12. Responder console: unverified reports in priority order with their reasons, evidence and Verify and Reject actions.*

# 10. Road-Network and Route Optimization

## 10.1 Graph representation

Each region's graph has nodes (road intersections and shape points kept at segment ends) and segments (directed or bidirectional edges with geometry). Separate adjacency lists exist for driving, which respects one-way streets, and walking, which ignores them. In Mumbai, for example, the graph has 7,205 nodes and 9,264 segments.

## 10.2 Strategies and cost function

Three strategies are computed for every request (`app/routing/router.py`):

```
SHORTEST           cost = length                        ignores flood information; respects closures
BALANCED           cost = t × (1 + 4  ρ²) + P            the recommendation
LOWEST_DISRUPTION  cost = t × (1 + 25 ρ²) + P            accepts long detours to stay off risky roads

t = segment length / speed        (driving: road-class speed; walking: 4.5 km/h)
ρ = segment risk 0..1             (Section 8.6)
P = 60 s on underpasses while R > 0.3
```

The square on ρ keeps low risk almost free while making high-risk segments expensive. Closed roads are removed for all three strategies. Segments with fresh confirmed deep water are removed for BALANCED and LOWEST_DISRUPTION only. SHORTEST deliberately ignores them so that the comparison shows what the flood-aware route avoids.

## 10.3 A* search

The search is A* with a binary heap. The heuristic is the straight-line (haversine) distance to the destination. For time-based costs, that distance is divided by the fastest speed in the region's graph. Both heuristics are admissible: straight-line distance never exceeds road distance, and every multiplier is at least 1. A* therefore returns the optimal path for each cost function. A test compares the A* cost with an independent Dijkstra search on the same graph.

Route ends are snapped to the nearest node of the right network, within 400 m. Ends further away are refused with `OUTSIDE_NETWORK`.

## 10.4 Alternatives and de-duplication

If the shortest or lowest-disruption path overlaps the recommended path by 90% or more of its length, it is not shown as a separate option. The user therefore sees only routes that actually differ.

## 10.5 Comparison and explanation

For the recommended route, the response gives:

- extra distance and time against the shortest route;
- the reduction in exposure (the length-weighted mean ρ);
- metres of high-risk road (ρ ≥ 0.5) avoided;
- reported and deep-water stretches avoided;
- closures avoided.

The explanation sentences are generated only from these numbers. Each route also has an information level: INCOMPLETE when rainfall is unavailable, REPORTED_DISRUPTION when it passes reported segments, and a no-reports level otherwise. Every route carries the disclaimer that lower reported disruption is not a guarantee of safety.

## 10.6 Worked example (actual output of the local build)

The following request was made to the running local API on 30 November 2026, with the six labelled demonstration reports present and no rain:

```http
POST /api/v1/routes
{ "region": "mumbai-pilot", "origin": { "lat": 19.01625, "lon": 72.85223 },
  "destination": { "lat": 19.06528, "lon": 72.87938 }, "mode": "drive" }
```

| Route | Time | Length | Exposure | High-risk road |
|---|---|---|---|---|
| Recommended (BALANCED) | 14.6 min | 7,475 m | 0.057 | 0 m |
| Shortest distance | 16.6 min | 6,950 m | 0.081 | 563 m |

*Table 14. Route options for Dadar East to Kurla, driving.*

The returned explanation read:

> "Recommended route avoids 563 m of high-risk road. It is 525 m longer than the shortest route (-2.0 min)."

The recommended route is faster here because the shortest route minimises distance, not time. The second line warned that the route still passes one stretch with an unchecked report. In the end-to-end test, closing a road on the recommended route (segment 7490) re-planned it from 14.6 to 18.1 minutes, and no returned route used the closed segment.

![Figure 13. Route comparison.](figures/fig07-route-comparison.jpg)

*Figure 13. Route comparison for this request: the recommended route (cyan), the shortest route (dashed) and the comparison card.*

## 10.7 Regional routing rules

| Error code | When |
|---|---|
| `CROSS_REGION` | Origin and destination are in two different regions; intercity routing is not supported |
| `WRONG_REGION` | Both ends are in a region other than the one requested |
| `NO_ROAD_NETWORK` | The ends are in a place without a road network |
| `OUTSIDE_COVERAGE` | One end is outside the region's network |

*Table 15. Route refusals.*

The router never stitches graphs together or invents a path across regions.

# 11. Emergency Shelter Intelligence

## 11.1 Shelter data

Shelters are candidate sites (schools, colleges and community centres) taken from OpenStreetMap: 52 in Mumbai, 89 in Chennai and 69 in Bengaluru. Each is marked `UNVERIFIED_CANDIDATE` with capacity, occupancy and step-free access set to unknown. NIVARA does not claim any of them is an official shelter or is open, and says so in the panel and in each site's reasons.

## 11.2 Ranking method

One Dijkstra search from the user's location computes recommended-route costs to every reachable node, up to two hours. Each site is snapped to its nearest node. Sites are excluded, with the reason shown, if they are:

- closed or full;
- not on the road network;
- unreachable without crossing blocked roads;
- in a critical zone, when a non-critical alternative exists.

The 15 cheapest sites get full path metrics and a score:

```
score = access    40 × max(0, 1 - eta / T)       T = 30 min walking, 20 min driving
      + site      25 × (1 - zone score / 100)
      + route     15 × (1 - route exposure)
      + capacity  10 × min(1, free places / 50)  (5 when unknown)
      + data      10 if verified, 3 if candidate
      - 15 if step-free access was requested and the site is known not to have it
```

The top five are returned with their breakdown and plain-language reasons.

## 11.3 Unknown information

Unknown capacity scores a neutral 5 of 10, never full marks. A candidate site scores 3 of 10 for data confidence against 10 for a verified one. A site is described as open only if it is verified and its status is OPEN, which no current site is.

## 11.4 Example

Ranking from the Dadar East station point by driving put Dr. Ambedkar College first with 87 points. Its breakdown was 38.6 access (0.7 min away), 25 site, 15 route, 5 capacity (unknown) and 3 data confidence. Sharda Mangal Karyalaya was second with 84 points.

![Figure 14. Shelter ranking.](figures/fig08-shelter-ranking.jpg)

*Figure 14. Shelter ranking from the route start, with the "not official shelters" notice and per-site reasons.*

# 12. Interactive Scenario Simulator

## 12.1 Inputs

A scenario sets four things:

- **Rainfall:** intensity 0–200 mm/h and a 24-hour total of 0–1000 mm. Presets run from "Light shower" to "Extreme".
- **Simulated reports:** up to 40, with a chosen depth and verified or unverified status.
- **Road closures:** up to 200, picked on the map.
- **Starting point:** whether to start from today's real reports and closures.

## 12.2 Recalculation

`POST /api/v1/scenarios/simulate` builds a risk state from the scenario and runs the same engine, router and shelter ranker as the live view. It returns zones, roads, simulated reports, a comparison of zone counts now and under the scenario, and optionally a route and a shelter ranking. Routes and shelters can also be requested against a scenario directly.

## 12.3 Separation from live data

Nothing in a simulation is saved. A test confirms that live zones, reports and closures are unchanged after a simulation. Every simulated object is labelled SIMULATED. The interface shows a "Simulation — not real conditions" banner and a dashed border, and "Back to live" discards the scenario.

## 12.4 Observed example

The "Very heavy" preset (75 mm/h, 220 mm in 24 hours, six simulated knee-deep reports), applied on top of the live state in Mumbai, changed the zone counts as follows:

| | Critical | High | Moderate | Low |
|---|---|---|---|---|
| Live | 1 | 1 | 0 | 208 |
| Simulated | 1 | 11 | 122 | 76 |

*Table 16. Zone counts, live and under the "Very heavy" scenario.*

![Figure 15. Scenario simulator.](figures/fig09-simulator.jpg)

*Figure 15. Scenario simulator with the "Very heavy" preset applied, showing the simulation banner and recoloured zones.*

# 13. Database and API Design

## 13.1 DynamoDB single-table layout

| Item | PK | SK | TTL |
|---|---|---|---|
| Incident | `INC#<region>` | `<region>~<epoch ms><hex>` | 30 days |
| Audit entry | `AUDIT#<incident id>` | ISO timestamp | 30 days |
| Road closure | `CLOSURE#<region>` | zero-padded segment id | none |
| Rain cache | `WEATHER` | 0.1° cell key, e.g. `19.0,72.9` | none |
| Rate-limit counter | `RL#<bucket>#<hashed client>` | window number | 1 hour |

*Table 17. Item layout.*

Here `<region>` is an operational region id (for example `chennai-south`) or a base place (for example `city:osm-n245589078`). Each city's reports therefore live in their own partition. The access patterns are:

- Reports in a region since time t: `Query PK = INC#<region> AND SK >= <region>~t`.
- One report: `GetItem` by its key (the region prefix in the id gives the partition).
- Closures in a region: `Query PK = CLOSURE#<region>`.
- Review: `UpdateItem` with a condition that the status is still UNVERIFIED.
- Rate limit: `UpdateItem ADD hits :one`, refused once the count exceeds the limit.

There are no scans and no secondary indexes. The table is provisioned at 5 read and 5 write capacity units. Locally, the same interface is implemented by an in-memory store and a JSON file store, which migrates older single-region files automatically.

## 13.2 Endpoints

| Method | Path | Auth | Purpose |
|---|---|---|---|
| GET | `/health` | — | Liveness, version, storage mode |
| GET | `/api/v1/coverage` | — | National counts and every region's coverage |
| GET | `/api/v1/states`, `/api/v1/districts?state=` | — | Registry browsing |
| GET | `/api/v1/locations/search?q=` | — | Ranked place search |
| GET | `/api/v1/locations/resolve?lat=&lon=` | — | What NIVARA has at a point |
| GET | `/api/v1/weather?lat=&lon=` | — | Rainfall at any point in India |
| GET | `/api/v1/regions`, `/api/v1/regions/{id}` | — | Operational regions |
| GET | `/api/v1/regions/{id}/zones` · `/incidents` · `/shelters` | — | Region-scoped data |
| GET | `/api/v1/meta` | — | Region area, history spots, stations, labels |
| GET | `/api/v1/zones` | — | Zone scores and road conditions |
| GET | `/api/v1/roads/{segmentId}` | — | One road with its evidence |
| GET, POST | `/api/v1/incidents` | — (POST rate-limited) | List or submit reports |
| GET | `/api/v1/incidents/{id}` | — | One report with review history |
| PATCH | `/api/v1/incidents/{id}/verify` | Responder | Verify or reject |
| GET | `/api/v1/shelters` | — | Shelter ranking |
| POST | `/api/v1/routes` | — | Route options |
| POST | `/api/v1/scenarios/simulate` | — | Scenario results |
| GET, POST, DELETE | `/api/v1/closures[/{segmentId}]` | Responder for changes | Road closures |
| POST | `/api/v1/auth/login` | — (rate-limited) | Responder token |
| GET | `/api/v1/auth/me` | Responder | Token owner |
| GET | `/api/v1/responder/queue` | Responder | Triage queue |
| GET | `/api/v1/insights` | — | Situation figures |
| POST | `/api/v1/demo/reset` | Responder | Re-seed demo reports (Mumbai only) |

*Table 18. API endpoints (version 2.0.0).*

## 13.3 Errors

Errors always use one envelope and carry the request id that also appears in the logs:

```json
{ "error": { "code": "VALIDATION_ERROR", "message": "Some details need fixing: severity must be between 1 and 4.",
             "details": [{ "field": "severity", "issue": "must be between 1 and 4" }],
             "requestId": "a1b2c3d4e5f6a7b8" } }
```

Error codes include:

- `VALIDATION_ERROR` and `INVALID_JSON` (400);
- `UNAUTHENTICATED` and `INVALID_CREDENTIALS` (401);
- `NOT_FOUND` and `REGION_NOT_OPERATIONAL` (404);
- `INVALID_TRANSITION` (409);
- `PAYLOAD_TOO_LARGE` (413, bodies over 16 KB);
- `OUTSIDE_INDIA`, `OUTSIDE_NETWORK`, `CROSS_REGION`, `WRONG_REGION`, `NO_ROAD_NETWORK` and `OUTSIDE_COVERAGE` (422);
- `RATE_LIMITED` (429, with `Retry-After`);
- `NO_DEMO_DATA` (400);
- `INTERNAL` (500).

## 13.4 Example: submit a report

```http
POST /api/v1/incidents
{ "lat": 19.04352, "lon": 72.86185, "severity": 2, "category": "WATERLOGGING",
  "description": "Water above knee near the bus stop" }
```

```json
{ "id": "mumbai-pilot~1795963857039a1b2c3", "regionId": "mumbai-pilot", "status": "UNVERIFIED",
  "zoneId": "Z097", "severity": 2, "severityLabel": "Knee-deep",
  "provenance": { "class": "COMMUNITY_REPORTED", "source": "Citizen report, not yet verified" },
  "message": "Report submitted. It is on the map now, marked unverified until a responder checks it." }
```

# 14. AWS Cloud Implementation and Deployment

## 14.1 Status

The AWS infrastructure is fully defined and scripted, and the exact Lambda package has been tested locally. **It has not been deployed at the time of writing**, because no AWS credentials were available on the development machine. Everything in this chapter describes configured infrastructure, not operational infrastructure. No AWS console screenshots are included because no resources exist yet.

## 14.2 Service architecture

![Figure 16. AWS deployment architecture.](figures/diagrams/d4-aws-deployment.png)

*Figure 16. AWS deployment architecture as defined by `infrastructure/template.yaml` and `infrastructure/deploy/deploy.py` (configured, not yet deployed).*

```mermaid
flowchart LR
  DEV["deploy.py"] -->|"refuses root"| STS["AWS STS"]
  DEV -->|"Lambda zip"| S3[("S3 artifacts bucket")]
  DEV -->|"template.yaml"| CFN["CloudFormation stack nivara"]
  DEV -->|"frontend zip"| AMP["Amplify Hosting"]
  CFN --> TBL[("DynamoDB")]
  CFN --> ROLE["IAM role"]
  CFN --> FN["Lambda nivara-api"]
  CFN --> FURL["Function URL"]
  CFN --> LG["Log group"]
  CFN --> AL["CloudWatch alarm"]
  S3 --> FN
```

| Resource | Configuration |
|---|---|
| DynamoDB table | PK/SK strings, TTL on `ttl`, 5 RCU / 5 WCU provisioned |
| IAM role | `GetItem`, `PutItem`, `UpdateItem`, `DeleteItem`, `Query`, `BatchWriteItem` on this table only; `CreateLogStream`, `PutLogEvents` on its own log group only |
| Lambda `nivara-api` | Python 3.12, arm64, 1024 MB, 20 s timeout; code from the private S3 bucket |
| Function URL | Auth type NONE (public API); CORS restricted to the configured origins; methods GET, POST, PATCH, DELETE |
| Log group | `/aws/lambda/nivara-api`, 7-day retention |
| CloudWatch alarm | Lambda `Errors` ≥ 5 |
| S3 bucket | `nivara-artifacts-<account>-<region>`, public access blocked, SSE-AES256 objects, lifecycle rule for old packages |
| Amplify Hosting | App `nivara`, branch `main`, manual zip deployment of the built frontend |

*Table 19. Configured AWS resources (region ap-south-1).*

## 14.3 Deployment process

`py infrastructure/deploy/deploy.py` performs these steps:

1. Checks the caller identity and refuses to run with root credentials.
2. Generates secrets into a git-ignored `.deploy/` folder: token secret and responder password hash.
3. Builds the Lambda zip, with all three region packs and the registry (1.4 MB).
4. Uploads the zip to the private S3 bucket.
5. Creates or updates the CloudFormation stack and points the function at the new code.
6. Builds the frontend with the Function URL and deploys it to Amplify.
7. Seeds demonstration reports.
8. Runs `scripts/e2e_journey.py` against the live URLs.

`--check` confirms credentials without creating anything.

## 14.4 Environment configuration

| Variable | Purpose |
|---|---|
| `STORE` | `memory`, `file` or `dynamodb` |
| `TABLE_NAME` | DynamoDB table name |
| `TOKEN_SECRET` | HMAC secret for responder tokens (32 or more characters) |
| `RESPONDERS_JSON` | Username to PBKDF2 hash map |
| `ALLOWED_ORIGINS` | CORS origins |
| `WEATHER_ENABLED` | Turns live rainfall fetches on or off |
| `DEFAULT_REGION` | Region used when none is given |
| `VITE_API_URL` | API base URL baked into the frontend build |

*Table 20. Environment configuration.*

## 14.5 Cost considerations

The design avoids always-on resources. Lambda, DynamoDB (provisioned at 5/5), CloudWatch, S3 and Amplify are billed by use or small fixed capacity. We have not verified the account's plan, Free Tier eligibility or actual charges, and we make no claim that the deployment is free. The setup guide recommends a zero-spend budget alert before deploying.

# 15. Security, Privacy and Reliability

## 15.1 Authentication and authorisation

**Responder accounts** are configured server-side as PBKDF2-SHA256 hashes (120,000 iterations, 16-byte salt). Plain-text passwords never appear in code, configuration or the frontend.

**Sign-in** returns an HMAC-SHA256 signed token:

- The token carries the subject, role and an expiry 8 hours ahead.
- Every responder action verifies the signature, the role, the expiry and that the user still exists.
- Comparisons use constant-time functions.
- An unknown username still runs a hash, to avoid an obvious timing difference.

Public endpoints are read-only, apart from report submission, which is rate-limited.

## 15.2 Input validation and API protection

- Bodies over 16 KB are refused.
- Unknown fields are rejected.
- Numbers are range-checked and text is length-limited.
- A honeypot field catches naive bots.
- Reports are limited to six per client per ten minutes, and sign-in attempts to ten per window.
- CORS is restricted to configured origins.

## 15.3 Data integrity

Reviews use conditional writes, so a report cannot be reviewed twice. Audit entries record every decision. Demonstration reports are labelled and are reset only through the demo endpoint, which leaves real reports untouched.

## 15.4 Abuse of the report channel

An unverified report can only raise the cost of a road in proportion to its trust; it can never close one. One person repeating a report adds nothing. Responders can reject reports. These measures limit the damage false reports can do, but they do not prevent coordinated abuse from many addresses (Chapter 19).

## 15.5 Privacy

- No account, name or phone number is collected from citizens.
- Client addresses are never stored. They are converted to a daily-rotating salted hash, used only for rate limiting and corroboration, and never returned by the API.
- Reports expire after 30 days.
- No personal information is committed to the repository; secrets live only in git-ignored local files.

## 15.6 External API failures and reliability

If Open-Meteo fails, the last cached value is shown as STALE, and after six hours it no longer contributes. Before any value exists, rainfall is UNAVAILABLE and route information is marked INCOMPLETE. Simulated values are never substituted. Two tests cover rain outage behaviour. The function is stateless, and the database is managed.

Known reliability limits include:

- cold starts on the first request;
- dependence on the public OSM tile servers for the basemap;
- a single AWS region.

# 16. Testing and Validation

## 16.1 Automated test suites

| Suite | File(s) | Tests | Result (30 Nov 2026) |
|---|---|---|---|
| API and incident workflow | `test_api_incidents.py` | 11 | Pass |
| API contract (frontend types) | `test_contract.py` | 7 | Pass |
| DynamoDB store (moto) | `test_dynamo_store.py` | 8 | Pass |
| Evidence, routing, triage scenarios | `test_intelligence.py` | 15 | Pass |
| Multi-region on real data | `test_multiregion.py` | 22 | Pass |
| Risk engine | `test_risk_engine.py` | 8 | Pass |
| Routing and scenarios | `test_routing_and_scenarios.py` | 11 | Pass |
| **Backend total** | pytest | **82** | **82 passed** |
| Frontend unit and component tests | Vitest + Testing Library | 20 | 20 passed |
| Type-check, lint, production build | `tsc -b`, oxlint, `vite build` | — | Pass, 0 lint warnings |
| Lambda package smoke test | `scripts/check_lambda_package.py` | 8 checks | 8/8 |
| End-to-end journey (local servers) | `scripts/e2e_journey.py` | 11 checks | 11/11 |

*Table 21. Automated test results. The backend and frontend suites also run in GitHub Actions on every push.*

## 16.2 Selected test cases

| Test case | Expected | Actual | Status |
|---|---|---|---|
| Submit a report | Stored as UNVERIFIED and listed | Stored and listed as UNVERIFIED | Pass |
| Verify without a token / with a forged token | 401 | 401 | Pass |
| Review an already reviewed report | 409 | 409 | Pass |
| Rate limit on reports | 429 with `Retry-After` | 429 with `Retry-After` | Pass |
| Dry weather and no reports | Every zone LOW | Every zone LOW | Pass |
| More rain | No zone score decreases | No zone decreased | Pass |
| Verified waist-deep report | Zone at least 80 (CRITICAL) | Override to 80 applied | Pass |
| Report freshness | Older reports carry less weight | Weight decays with age | Pass |
| Repeat reports from one person | Not counted as corroboration | Counted as duplicates only | Pass |
| Report road association | Linked to its own road, not distant ones | As expected | Pass |
| Unverified deep report on a road | Penalises, never blocks | Road remains routable | Pass |
| Closure on the recommended route | Every returned route avoids it | Avoided; re-planned 14.6 → 18.1 min (e2e) | Pass |
| A* cost equals Dijkstra | Identical optimal cost | Identical | Pass |
| Scenario run | Live data unchanged | Unchanged | Pass |
| Rain source failure | STALE/UNAVAILABLE, everything else works | As expected | Pass |
| All 36 states/UTs registered | Present incl. Ladakh, Andaman and Nicobar | Present | Pass |
| Search "Coimbatore", "Hyderabad" and others | Correct state for each of 8 cities | Correct | Pass |
| Report in Chennai | Not visible in Mumbai or Bengaluru | Isolated | Pass |
| Report in Delhi (no network) | Stored under the base place | Stored, message says no routing | Pass |
| Local route in each region | Route on that region's graph | Routes in all 3 regions | Pass |
| Closure in Chennai | Chennai route avoids it; Mumbai unaffected | As expected | Pass |
| Intercity and wrong-region routes | Refused with specific error | `CROSS_REGION`, `WRONG_REGION`, `NO_ROAD_NETWORK` | Pass |
| Lambda package with Function URL events | Health, zones, report, route, Chennai route answer | 8/8 checks | Pass |

*Table 22. Selected test cases (all executed).*

## 16.3 Manual validation

We checked the application by hand in a browser on desktop (1280–1440 px) and at 375 px phone width. The checks covered:

- the national view, search, the state and district browser and Hyderabad as a base place;
- Chennai routing (Guindy to Vadapalani, walking, 6.6 km) and region switching with no data carried across;
- the Mumbai workflow from report to verification to route change;
- the simulator, shelter ranking and the responder console.

There were no console errors on a clean load. The screenshots in this report were captured from the local build on 30 November 2026. During capture we found and fixed a defect: opening a region through a direct link did not zoom the map to the region.

## 16.4 Not tested

- **Deployment** on AWS has not been tested, because the stack has not been deployed.
- There is **no automated browser suite** (such as Playwright).
- **Performance** has not been load-tested.
- The **risk score** has not been validated against observed floods.

# 17. Results and Discussion

## 17.1 Functional outcomes

All functional requirements F1–F11 are implemented and tested on a local build. F12 (public deployment) is configured but not executed. The citizen-to-responder-to-route workflow works end to end. A report appears immediately as unchecked. Verification raises the zone and changes road conditions, and routes and shelter rankings respond.

## 17.2 Route behaviour

In the Dadar East to Kurla example, the recommended route avoided 563 m of high-risk road for 525 m of extra distance. It was also two minutes faster than the distance-shortest route. Closing a road on the recommended route always produced a route that avoided it. These are results on the demonstration state of the prototype and say nothing about real-world travel times, which would also depend on traffic.

## 17.3 Incident processing

Evidence behaves as designed in tests:

- older reports lose weight;
- distinct reporters corroborate and repeat submissions do not;
- reports are linked only to nearby roads;
- unverified reports never close roads.

## 17.4 Risk calculations

With dry weather and no reports, every zone is Low. The "Very heavy" scenario raised 134 of 210 Mumbai zones above Low, concentrated in low-lying zones because rain points scale with susceptibility. Whether these zones match real flooding is unknown, because the weights are uncalibrated.

## 17.5 Regional coverage

| Area | Search | Rain | Reports | Zones, roads | Routing | Shelters | Simulator | Class |
|---|---|---|---|---|---|---|---|---|
| Mumbai pilot | Yes | Yes | Yes | Yes, with history | Yes | Candidates | Yes | Full |
| Chennai pilot | Yes | Yes | Yes | Yes, no history | Yes | Candidates | Yes | Partial |
| Bengaluru pilot | Yes | Yes | Yes | Yes, no history | Yes | Candidates | Yes | Partial |
| Other registered places | Yes | Yes | Stored, shown | No | No | No | No | Base map only |

*Table 23. Coverage matrix. All three pilots were tested on a local build only.*

## 17.6 Deployment

Not yet deployed. The deployment script and template are complete, and the package they deploy passes its smoke test locally.

## 17.7 Performance

We have not measured performance formally. The 1.4 MB Lambda package needs no native dependencies. Pack loading and route computation felt immediate during manual testing on a laptop, but this is an impression, not a measurement.

# 18. Innovation and Real-World Impact

## 18.1 Bharat impact

Urban flooding disrupts work, school and emergency access in Indian cities every monsoon. NIVARA is designed for Indian conditions:

- **Local terminology:** depth is described in body terms (ankle, knee, waist).
- **Dense, mixed road networks:** routing covers both walking and driving.
- **Patchy official open data:** the system is built on open data and labels its gaps.
- **Low-friction reporting:** citizens can report without an account.

The national registry means any Indian city can be searched today. A new city can be brought to Partial coverage with a configuration file and one pipeline run, with no code change.

## 18.2 Technical innovation

What we believe is distinctive is the chain from evidence to decision:

- reports carry a measured confidence, separate from their hazard;
- evidence is linked to specific road segments;
- the router uses that evidence with an explicit rule that only verified evidence can close a road;
- every recommendation explains its cost in numbers.

The multi-region design is computed rather than asserted. Coverage classes come from the data actually present, and the router refuses to invent routes where no graph exists.

## 18.3 Potential use

A municipal ward office or a volunteer network could run NIVARA for one city during the monsoon. They would use the responder console to triage reports and the simulator to plan for forecast heavy rain. Citizens could use the public map. Any such use would need a real pilot, a partner who verifies shelters, and calibration of the weights (Chapter 20).

## 18.4 Scaling across India

The architecture scales by adding region packs and partitions, not code. Today the packs ship inside the Lambda package. Beyond a few dozen regions they should move to S3 and be loaded per container on first use. This is scalability of design. National operational coverage has not been achieved.

# 19. Limitations

1. **Geographic coverage.** Flood intelligence exists in three areas covering a few tens of square kilometres each. The rest of India has search, rainfall and reports only.
2. **No validation.** The zone score and every weight are expert choices and have not been calibrated against observed floods. They are not probabilities.
3. **Missing history.** Chennai and Bengaluru have no cited flood history, so their scores rest on rain, terrain and reports.
4. **Rainfall resolution.** A global forecast model gives effectively one value per area. It cannot show street-level differences, and it is a forecast product, not gauge observations.
5. **Terrain resolution.** Elevation at 90 m is coarse for street-level drainage. Drains, culverts and pumping are not modelled.
6. **Community reports.** Reports may be wrong or malicious. Trust weighting and the no-closure rule limit harm, but coordinated abuse from many addresses is not prevented.
7. **Shelters.** All sites are unverified OpenStreetMap candidates with unknown capacity and accessibility.
8. **Routing.** Speeds are road-class assumptions with no live traffic. Walking uses the road network, not footpaths.
9. **Registry accuracy.** Eighteen districts are assigned to a state by bounding box, and the box-based point-to-state guess can be wrong near borders.
10. **External dependence.** The system depends on Open-Meteo, the Overpass API (for rebuilding data) and OSM tiles.
11. **Deployment.** The system has not yet been deployed or tested on AWS, so cold-start behaviour, live latency and cost are unknown.
12. **No field pilot.** No user study or real-world pilot has been conducted, so there are no impact measurements.

# 20. Future Scope

All items below are future enhancements, not existing features.

- **More cities.** Add region packs for other flood-prone cities and move packs to S3 for lazy loading at scale.
- **Government data.** Integrate IMD observations and municipal rain gauges where access is granted, and official relief-centre lists where they are published.
- **Better rainfall and terrain.** Use nowcasts, higher-resolution elevation and drainage-network data.
- **Ground-verified observations.** Partner with ward offices or volunteer groups so that more reports are verified on the ground.
- **Calibration and ML.** Use verified reports as labelled data to calibrate the weights. Then train and properly validate a model, with held-out events, if enough data accumulates.
- **Corroboration.** Add photo evidence, reporter reputation and anomaly detection for coordinated abuse.
- **Routing.** Add live traffic, footpath networks and, once multiple adjacent regions exist, intercity routing.
- **Shelters.** Add partner-verified capacity, opening status and accessibility.
- **Pilot study.** Run a monsoon pilot with defined measures, such as review time and route avoidance of verified deep water, as outlined in `docs/impact-measurement.md`.

# 21. Conclusion

Urban flooding in India is local, recurring and poorly served by citywide alerts. NIVARA connects the information people actually need in one workflow: where water is, how far each report can be trusted, which roads it affects, how to travel around it and where to go. The implemented system has:

- a trust-aware evidence model for citizen reports;
- an explainable zone and road risk engine;
- evidence-aware A* routing with stated trade-offs;
- shelter ranking that keeps unknown information unknown;
- a scenario simulator that never touches live data;
- a multi-region architecture with a national registry of 36 states and UTs and three operational pilot regions.

It runs on a serverless AWS design (Lambda, DynamoDB, Amplify, CloudFormation) that is fully scripted, but it has not yet been deployed. It is backed by 82 backend tests, 20 frontend tests and end-to-end and package checks, all passing.

NIVARA is a working prototype, not a validated warning system. Its numbers are transparent but uncalibrated, and its coverage is three pilot areas. What it shows is that a small, inspectable system can turn scattered flood observations into concrete, explained decisions. It also shows that adding a city is a data task rather than a rewrite. With verified ground data and a real monsoon pilot, that foundation could become a useful tool for Indian cities.

# References

- [R1] Techfest IIT Bombay, *Campus to Cloud Hackathon sponsored by AWS*, problem brief and judging criteria provided to participants, 2026.
- [R2] OpenStreetMap contributors, *Copyright and License (ODbL 1.0)*. https://www.openstreetmap.org/copyright
- [R3] OpenStreetMap Wiki, *Overpass API*. https://wiki.openstreetmap.org/wiki/Overpass_API
- [R4] Open-Meteo, *Weather Forecast API documentation*. https://open-meteo.com/en/docs
- [R5] Open-Meteo, *Elevation API documentation* (Copernicus DEM GLO-90). https://open-meteo.com/en/docs/elevation-api
- [R6] OpenStreetMap Foundation, *Tile Usage Policy*. https://operations.osmfoundation.org/policies/tiles/
- [R7] Leaflet, *Leaflet documentation*. https://leafletjs.com/
- [R8] Amazon Web Services, *Lambda function URLs*. https://docs.aws.amazon.com/lambda/latest/dg/lambda-urls.html
- [R9] Amazon Web Services, *What is Amazon DynamoDB?* https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/Introduction.html
- [R10] Amazon Web Services, *What is AWS Amplify Hosting?* https://docs.aws.amazon.com/amplify/latest/userguide/welcome.html
- [R11] Amazon Web Services, *What is AWS CloudFormation?* https://docs.aws.amazon.com/AWSCloudFormation/latest/UserGuide/Welcome.html
- [R12] Free Press Journal, *Mumbai: BMC's monsoon remedial measures fail to hold water*, 4 July 2022. https://www.freepressjournal.in/amp/mumbai/mumbai-bmcs-monsoon-remedial-measures-fail-to-hold-water
- [R13] Free Press Journal, *Mumbai: Flood gauges for better monsoon preparedness*, 12 December 2022. https://www.freepressjournal.in/amp/mumbai/mumbai-flood-guages-for-better-monsoon-preparedness
- [R14] Free Press Journal, *Mumbai flood woes persist despite BMC mitigation measures*, 21 August 2025. https://www.freepressjournal.in/mumbai/mumbai-flood-woes-persist-despite-bmc-mitigation-measures-rail-services-hit-near-sion-kurla
- [R15] P. E. Hart, N. J. Nilsson and B. Raphael, "A Formal Basis for the Heuristic Determination of Minimum Cost Paths," *IEEE Transactions on Systems Science and Cybernetics*, vol. 4, no. 2, pp. 100–107, 1968.
- [R16] E. W. Dijkstra, "A note on two problems in connexion with graphs," *Numerische Mathematik*, vol. 1, pp. 269–271, 1959.

Thresholds cited from secondary sources are attributed in the text as "widely reported". These are the 50 mm/h Mumbai storm-drain design intensity and IMD's 204.5 mm/24 h "extremely heavy" category. We did not consult the primary documents for them within this project.

# Appendix A. Implementation status

The full implementation-verification matrix, with the evidence for each item, is in `docs/report/implementation-status.md`. It classifies every feature as Implemented, Partial, Simulated or Planned, and points to the source file and the test that demonstrates it.
