# Data provenance

NIVARA never silently replaces failed live data with simulated data. Every object returned by the API carries `provenance: {class, source, observedAt?, fetchedAt?, demonstration?}`.

## Provenance classes

| Class | Meaning | Where it appears |
|---|---|---|
| LIVE | Fetched from an external source within its freshness window, or computed from live inputs | Rainfall (< 60 min old), zone index in live mode |
| COMMUNITY_REPORTED | Citizen report not yet verified (or rejected) | Reports |
| VERIFIED | Confirmed by a signed-in responder, with audit entry | Reports, road closures |
| SIMULATED | Produced by the scenario simulator, or demo-seed data | Scenario zones/roads/routes/shelters, simulated reports, demo-seed reports |
| STALE | Last real value older than its window | Rainfall when Open-Meteo fails (> 60 min) |
| UNAVAILABLE | No real value exists | Rainfall before the first successful fetch |
| REFERENCE | Static open dataset snapshot (with `demonstration: true` for placeholders) | Candidate shelters, historical spots |

## External sources

| Data | Source | URL | Coverage | Update behaviour | Licence / limits | Use |
|---|---|---|---|---|---|---|
| States/UTs, districts, cities of India | OpenStreetMap via Overpass (`admin_level` 4/5, `place=city`) | https://overpass-api.de | All of India | Snapshot by `pipeline/build_india_registry.py` | ODbL 1.0 | Search, state/district browser, point → state. Boxes approximate; boundaries are not drawn — official boundaries are published by the Survey of India |
| Roads | OpenStreetMap via Overpass API | https://overpass-api.de | Each region's box (`pipeline/regions/*.json`) — Mumbai 19.005–19.075 N, 72.835–72.895 E; Chennai 12.975–13.055 N, 80.200–80.265 E; Bengaluru 12.900–12.960 N, 77.610–77.690 E | Snapshots taken 2026-11-28 (Mumbai) and 2026-11-30 (Chennai, Bengaluru) | ODbL 1.0, attribution | Segment and node counts per region in [coverage-matrix.md](coverage-matrix.md) |
| Waterways, places, schools/colleges/community centres, stations, hospitals | OpenStreetMap via Overpass | as above | Pilot bbox | Same snapshot | ODbL 1.0 | Near-water factor, zone names, candidate shelters, route presets |
| Elevation | Copernicus DEM GLO-90 via Open-Meteo Elevation API | https://open-meteo.com/en/docs/elevation-api | Global, 90 m | Static | CC BY 4.0 (Open-Meteo); Copernicus attribution | 7 samples per zone → mean, min, relative elevation, slope |
| Rainfall | Open-Meteo Forecast API, `hourly=precipitation`, at the region centre or the requested point (rounded to a 0.1° cell) | https://api.open-meteo.com/v1/forecast | Global model grid (coarser than a zone) | Fetched on demand, cached 15 min in DynamoDB; STALE after 60 min | Free for non-commercial use under 10,000 calls/day; CC BY 4.0 | Last-hour, 3-hour and 24-hour totals |
| Historical waterlogging | Free Press Journal articles (2022–2025) | listed in `pipeline/history_sources.json` | 5 spots in Mumbai; none yet for Chennai or Bengaluru | Manual | Facts with citation | HISTORICAL context factor; coordinates approximate |
| Basemap | OpenStreetMap standard tiles | https://tile.openstreetmap.org | Global | Live | OSM tile usage policy; attribution | Visual context only |

Sources evaluated and not used: IMD APIs (access by request/IP whitelisting; not reliable within the deadline), MCGM rain-gauge portal (no documented public API found), CARTO basemaps (now require an API key), satellite flood maps (too coarse for streets / too slow to process).

## Simulated and demonstration data

- **Scenario simulator:** rainfall, simulated reports and closures exist only in the request; nothing is persisted. Simulated reports are placed deterministically on roads in the most susceptible zones.
- **Demo seed:** six reports near publicly reported flooding spots, stored with `source: DEMO_SEED` and shown as SIMULATED with "demo" wording. *Reset demo data* replaces only these; real reports are never touched.
- **Candidate shelters:** 52 schools, colleges and community centres from OSM, `demonstration: true`, capacity/occupancy/accessibility `null` (displayed as unknown).

## Limitations

- Model rainfall is effectively uniform over the 50 km² pilot; zone differences come from terrain, history and reports.
- 90 m elevation cannot resolve street-level drainage; relative elevation is a coarse proxy.
- OSM may miss lanes or have outdated one-way tags; routes only use mapped roads (snapshot date shown in `/health`).
- Historical coordinates are approximate (± a few hundred metres).

## Fallbacks

| Failure | Behaviour |
|---|---|
| Open-Meteo down | Last real snapshot shown as STALE with age; after 6 h rain contributes 0 and confidence is LOW; if never fetched: UNAVAILABLE |
| Basemap down | Zones, roads, markers and routes still render on the dark background; a notice is shown |
| API unreachable | Last successful data stays on screen; "Offline" badge; actions show an error with retry |
