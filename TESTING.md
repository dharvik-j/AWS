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

## Evidence, routing and triage upgrade (30 Nov 2026)

`backend/tests/test_intelligence.py` covers the twelve required scenarios; all pass.

| # | Scenario | Test |
|---|---|---|
| 1 | Report freshness | `test_freshness_lowers_the_relevance_of_older_reports` |
| 2 | Verification persists, confidence rises | `test_verification_persists_and_changes_evidence` |
| 3 | Corroboration without double counting | `test_corroboration_counts_distinct_people_not_repeat_submissions`, `test_incompatible_depths_do_not_corroborate` |
| 4 | Road association | `test_report_is_linked_to_its_road_and_not_to_distant_ones` |
| 5 | Route comparison matches the graph | `test_route_figures_match_the_graph` |
| 6 | Road closure on the recommended route | `test_closure_on_recommended_route_is_avoided_and_explained` |
| 7 | Unverified evidence penalises, never closes | `test_unverified_report_penalises_without_blocking` |
| 8 | Explainable prioritisation | `test_prioritisation_orders_and_explains`, `test_priority_parts_are_bounded` |
| 9 | Shelter ranking reflects known information | `test_shelter_ranking_reflects_known_information` |
| 10 | Scenario leaves live data intact | `test_scenario_leaves_live_state_intact` |
| 11 | Rain source failure | `test_rain_outage_is_reported_and_everything_else_works`, `test_cached_rain_goes_stale_when_source_fails` |
| 12 | Full citizen → responder → route workflow | `test_full_workflow` |

Totals after this upgrade: **backend 60 passed, frontend 20 passed**, type-check and build pass, zero lint warnings, end-to-end journey 11/11, Lambda package check 5/5. Checked in the browser: situation summary, responder console (priority reasons, evidence, review history), route cards with evidence and the trade-off table, road detail.

## India-wide expansion (30 Nov 2026)

`backend/tests/test_multiregion.py` runs against the real data in the repository — the India registry and all three region packs — and skips only if that data is missing.

| Requirement | Test |
|---|---|
| Every state and UT registered (36), including Ladakh and the Andaman and Nicobar Islands | `test_every_state_and_ut_is_registered` |
| Search tells same-named places apart by state (Chennai, Hyderabad, Kolkata, Jaipur, Kochi, Ahmedabad, Pune, Coimbatore) | `test_location_search_is_disambiguated_by_state` |
| A region with flood intelligence is ranked above the plain city | `test_operational_region_is_ranked_first` |
| Points outside India are refused | `test_coordinates_are_validated_against_india` |
| Coverage classes come from the data: Mumbai Full, Chennai and Bengaluru Partial, Hyderabad Base map only | `test_coverage_classes_are_honest` |
| A report in one city never appears in another | `test_reports_stay_in_their_own_region` |
| A report in a city without a road network is stored under that city and says it can't affect routes | `test_report_outside_operational_regions_goes_to_its_city` |
| Closures and shelters belong to their region | `test_closures_and_shelters_are_regional` |
| Each region routes on its own road graph | `test_local_route_uses_the_regions_own_graph` (×3) |
| Closing a road in Chennai reroutes in Chennai | `test_closed_road_is_avoided_in_another_city` |
| Intercity, wrong-region and no-network routes are refused, not invented | `test_unsupported_routes_are_refused_not_invented` |
| Rainfall is fetched for the requested coordinates | `test_weather_uses_the_selected_coordinates` |
| Demo data exists only for the Mumbai pilot | `test_demo_data_exists_only_for_mumbai` |

All earlier Mumbai tests run unchanged against the default region.

Results on 30 Nov 2026, local build:

| Check | Result |
|---|---|
| Backend tests (all, incl. 22 multi-region) | **82 passed** |
| Frontend tests · type-check · lint · production build | 20 passed · pass · 0 warnings · pass |
| End-to-end journey (Mumbai, on the multi-region backend, with migration of an existing local store) | 11/11 |
| Lambda package (1.36 MB, all three regions + registry) invoked with Function URL events | 8/8: health, zones, report, route, outside India refused, Delhi report stored as a base place, 36 states bundled, Chennai route |
| Registry | 36 states/UTs, 787 districts, 498 cities; every city and 769 districts placed in a state by its OSM boundary, the other districts by box |

Checked in the browser (desktop and 375 px): India map with all three regions; search "Chennai" (region first, then city and district, each with its state); Chennai opens with its own 15,514 road segments, 281 zones and Chennai stations; walking route Guindy → Vadapalani (6.6 km); Hyderabad shows Base map only with live rainfall, and Route/Shelters/Simulate/Responder explain that they need a region; switching Chennai → Hyderabad → Bengaluru carries no data across; no console errors on a clean load.

Not verified: anything on AWS (not deployed), and real-world accuracy of the scores in any city.

## Known gaps

- No automated browser (Playwright) suite; the UI journey was checked manually in a browser.
- AWS deployment verification pending credentials.
- Multi-region behaviour is tested on three regions only; no test covers dozens of packs in one Lambda container.
