# Engineering ledger

Last updated: 29 Nov 2026.

## Acceptance gates

| Gate | Status | Evidence |
|---|---|---|
| Frontend builds successfully | PASS | `npm run build` |
| Backend starts successfully | PASS | local server + Lambda package smoke test |
| Interactive map works | PASS | manual browser check |
| Geographic layers load | PASS | 210 zones, 9,264 roads, waterways, shelters, history |
| Incident creation works | PASS | API tests, e2e, browser |
| Incident data persists | PASS | file store locally; DynamoDB store implemented, not yet run on AWS |
| Risk engine produces explainable scores | PASS | breakdown + overrides + confidence tests |
| Road graph loads | PASS | ~60 ms load |
| Route calculation works | PASS | A* = Dijkstra test |
| Closed roads are avoided | PASS | API test, e2e, browser |
| Shelter ranking works | PASS | tests + browser |
| Scenario changes update relevant outputs | PASS | zones, roads, routes, shelters recompute in one call |
| Frontend/backend integration works | PASS | browser journey, no console errors |
| Responsive interface works | PASS | 375 px and desktop checked |
| Automated tests run | PASS | 30 backend + 16 frontend + 11 e2e |
| No critical runtime errors | PASS | console clean during journey |
| AWS deployment verified | **BLOCKED** | no AWS credentials on the build machine; deploy script ready |
| Submission documentation exists | PASS | README, docs/, TESTING.md |

## Completed

- City-pack builder from OpenStreetMap + Open-Meteo elevation; cited historical spots
- Backend: risk engine, A* router, shelter ranking, scenario engine, incidents, closures, responder auth, rate limiting, DynamoDB/file/memory stores, Lambda handler, local server
- Frontend: map, overview/zone detail, report, route, shelters, simulator, responder console, provenance badges, loading/empty/error states, mobile layout
- CloudFormation template + one-command deploy script + live e2e check
- Documentation set
- Renamed the product to NIVARA ("Intelligence for safer cities"): new hexagon-contour mark, wordmark, favicon, web manifest, page metadata; `nivara` infrastructure names (nothing was deployed, so no resources needed migrating)
- Copy and design pass: plain-language UI and error messages, consistent demo/simulated labels, IST timestamps, flatter tags and sentence-case headings, tablet/mobile fixes, API reference, rewritten README/demo script (regression: all suites green)
- India-wide expansion: national registry of states/UTs, districts and cities (OSM); location search and state/district browser; India-first map; three operational regions (Mumbai Full, Chennai and Bengaluru Partial) built by one parameterised pipeline; per-region reports, closures, routing and shelters with isolated DynamoDB partitions; rainfall by coordinates; base-map-only places accept reports; coverage classes computed from data; cross-region and no-network routes refused with specific errors; region onboarding guide and coverage matrix

## Blocked

- AWS deployment — needs credentials in a terminal on this machine (`aws login` or `aws configure sso`, region ap-south-1), then `py infrastructure/deploy/deploy.py`.

## Deployed

- Nothing yet.

## Next (after deployment)

- Put the live URL into README.md and docs/aws-build-summary.md
- Record the demo video from docs/demo-script.md
- Publish the repository (after review of its contents)
