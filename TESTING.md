# Testing

Results below are from the development machine (Windows 11, Python 3.14, Node 24), last re-run on 29 Nov 2026 after the copy and design pass. The AWS deployment has not been tested yet (no credentials available); the same end-to-end script runs automatically at the end of `infrastructure/deploy/deploy.py`.

## Commands

```powershell
cd backend;  py -m pytest -q
cd frontend; npm test
cd frontend; npm run build
py scripts/e2e_journey.py --api http://localhost:8000 --web http://localhost:5173 --credentials backend/.localdata/responder-credentials.txt
```

## Results

| Suite | Result |
|---|---|
| Backend unit + API tests (pytest) | **30 passed** in 0.6 s |
| Frontend unit tests (Vitest + Testing Library) | **16 passed** |
| Frontend type-check + production build (`tsc -b && vite build`) | **Pass** — JS 90 KB + 51 KB gzipped (map chunk lazy-loaded) |
| End-to-end journey vs local servers | **11/11 checks passed** |
| Lambda package smoke test (zip built by the deploy script, extracted, invoked with Function URL events) | **Pass** — health 200, route 200, report 201; 356 KB package |
| Browser console errors during manual journey | **None** |

### Backend coverage (backend/tests)

- Health, 404/405 handling, invalid JSON, request ids, CORS headers
- Report submission persists as UNVERIFIED; listing; validation (range, unknown fields, length, honeypot, outside pilot area); rate limit returns 429 with Retry-After
- Verification: 401 without/with forged token, verify, 409 on second review, reject, 404, invalid decision, audit trail
- Demo reset re-seeds only demo-labelled reports; real reports survive
- Risk: class thresholds; dry + no reports = all LOW; rain raises every zone monotonically; additive breakdown; rain normalisation; verified-severe override to CRITICAL; rejected reports ignored; report decay with age; stale rain lowers confidence; verified knee-deep report blocks nearby road for driving but not walking
- Routing: snapping and geometry; **closing a segment on the recommended route makes every returned route avoid it** (live closure via responder API, and scenario closure without persistence); closures require auth; recommended exposure ≤ fastest exposure under a heavy scenario; A* cost equals an independent Dijkstra; outside-area 422
- Scenarios: simulated zones/rain labelled SIMULATED, nothing persisted, more rain never lowers any zone, shelter ranking changes when the top shelter is marked FULL, validation errors

### Frontend coverage (frontend/src/test)

- API client: error envelope → `ApiError`, network failure → NETWORK, JSON body
- Provenance badges for all classes; demo label; risk badge
- Scenario controls: presets, sliders, depth
- Report form: requires depth and location; valid submit calls the API and shows UNVERIFIED confirmation
- Route comparison renders all routes, impassable warning, explanation; selecting a route; empty and error states
- Shelter list keeps unknown capacity unknown, labels demo sites, lists exclusions, "Route here"

### End-to-end journey (scripts/e2e_journey.py, local)

```
PASS  health  ok
PASS  zones + live rainfall provenance  210 zones, rain LIVE
PASS  submit citizen report (UNVERIFIED)
PASS  report persisted and listed  status UNVERIFIED
PASS  verification requires auth  401
PASS  rainfall scenario raises risk  High+Critical zones 3 -> 18
PASS  closing a road on the route reroutes  closed segment 7490; 14.6 -> 18.1 min
PASS  shelter ranking  top: SIES College of Commerce & Economics (74)
PASS  responder login  token issued
PASS  responder review persists  test report rejected (hidden from map)
PASS  frontend reachable  frontend served
11/11 checks passed
```

### Manual browser journey (local, built-in browser)

Map with real OSM roads and zones → zone click shows index breakdown → report submitted from the map (zone Z097, UNVERIFIED) → responder sign-in → verify → zone rose to HIGH (60) and nearby roads turned red for driving → simulation "Very heavy": High zones 2 → 11 → Dadar East → Kurla drive: fastest crosses 2 impassable segments, recommended crosses 0 → closing a road on the recommended route (Eastern Express Highway segment) re-planned it (19.8 → 20.3 min) → shelters ranked with reasons and "capacity unknown" → mobile 375 px layout checked.

## Regression run after the copy and design pass (29 Nov 2026)

| Check | Result |
|---|---|
| Backend tests | 30 passed |
| Frontend tests (updated for new wording) | 16 passed |
| Type-check + production build | Pass |
| End-to-end journey vs local servers | 11/11 |
| Lambda package (357 KB) invoked with Function URL events | health 200, report 201 with the new confirmation message |
| Browser: overview, report validation, route (live + simulated), simulator comparison, shelters | Working, new wording shown |
| Layouts checked | Desktop, tablet (768 px), mobile (375 px) |
| Browser console errors | None |

## Known gaps

- No automated browser (Playwright) suite; the UI journey was checked manually in a browser.
- AWS deployment verification pending credentials.
