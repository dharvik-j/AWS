# Region coverage matrix

What NIVARA actually has for each part of India, as of 30 Nov 2026. The same figures are served live by `GET /api/v1/coverage`; they are computed from the data files, not typed in by hand.

## Operational regions

| | Mumbai — Dadar · Sion · Kurla · BKC | Chennai — T. Nagar · Guindy · Velachery · Adyar | Bengaluru — Koramangala · HSR Layout · Silk Board · Bellandur |
|---|---|---|---|
| Region id | `mumbai-pilot` | `chennai-south` | `bengaluru-southeast` |
| State | Maharashtra (IN-MH) | Tamil Nadu (IN-TN) | Karnataka (IN-KA) |
| **Coverage** | **Full** | **Partial** | **Partial** |
| Area (box) | 19.005–19.075 N, 72.835–72.895 E | 12.975–13.055 N, 80.200–80.265 E | 12.900–12.960 N, 77.610–77.690 E |
| Road network (OSM) | 9,264 segments · 7,205 nodes | 15,514 segments · 12,050 nodes | 12,497 segments · 9,685 nodes |
| Risk zones (300 m hexagons) | 210 | 281 | 208 |
| Terrain (Copernicus GLO-90) | Yes | Yes | Yes |
| Live rainfall (Open-Meteo) | Yes | Yes | Yes |
| Cited flood history | 5 spots (press, 2022–2025) | **None yet** | **None yet** |
| Shelters | 52 candidate sites (OSM), capacity unknown | 89 candidate sites, capacity unknown | 69 candidate sites, capacity unknown |
| Citizen reports + responder review | Yes | Yes | Yes |
| Routing (A*, 3 strategies) | Yes, inside the region | Yes, inside the region | Yes, inside the region |
| Simulator | Yes | Yes | Yes |
| Demo reports | Six, labelled demo | None — real reports only | None — real reports only |
| Map data snapshot | 28 Nov 2026 | 30 Nov 2026 | 30 Nov 2026 |

Why "Partial": without cited flood history, a zone's score comes from rainfall, terrain, nearness to water and reports only. Nothing is filled in to make up for the gap.

## The rest of India

| What | Coverage | What works |
|---|---|---|
| Every state and UT in the registry | Base map only | Search, state browser, live rainfall at any point, reports (stored under the state, shown on the map) |
| Every district and city in the registry | Base map only | Search, live rainfall, reports (stored under the city when one is within 40 km, otherwise the state) |
| A point outside India | Not covered | Refused with `OUTSIDE_INDIA` |

"Base map only" means no road network, so there are no risk zones, road conditions, routes or shelters, and the app says so on the place's panel and on every tab that needs a road network. Routes between two regions, or in a place without a network, are refused with a specific reason.

## What none of the classes mean

- A coverage class describes **what data NIVARA has**, never whether a place is safe.
- NIVARA has no link to any city corporation, state disaster authority or national agency. No region is officially endorsed.
- Nothing is deployed on AWS yet; all of the above has been verified on a local build (see [TESTING.md](../TESTING.md)).

## Moving a region up

| From → to | What it takes |
|---|---|
| Base map only → Partial | Add a region config and run the pipeline ([region-onboarding.md](region-onboarding.md)) — about ten minutes of public API calls |
| Partial → Full | A cited flood-history file for the city (every spot with a source URL) |
| Full → validated | Not a coverage class: needs calibration against observed floods and a partner who verifies shelters — see [impact-measurement.md](impact-measurement.md) |
