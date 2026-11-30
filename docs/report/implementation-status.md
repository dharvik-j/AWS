# NIVARA — Implementation status

Verified against the source code, data files and executed tests on 30 November 2026 (local build). Status values:

- **Implemented:** the code exists, is wired into the application and is exercised by a test or a manual check listed here.
- **Partial:** it works, but with a stated gap.
- **Simulated:** it produces simulated or demonstration data by design.
- **Configured:** it is defined in code but has not been executed.
- **Planned:** it does not exist yet.

## Citizen and responder workflow

| Feature | Status | Evidence (source) | Verified by |
|---|---|---|---|
| Anonymous report submission (depth, category, note) | Implemented | `backend/app/api/routes.py` POST `/incidents`; `frontend/src/features/incidents/ReportPanel.tsx` | `test_create_incident_persists_as_unverified`; frontend "submits a valid report"; e2e step 3 |
| Validation, honeypot, 16 KB body limit | Implemented | `app/api/validation.py`, `app/api/http.py` | `test_incident_validation_errors`, `test_invalid_json_body` |
| Rate limiting (6 reports / 10 min; 10 logins / window) | Implemented | `routes.py` `rate_limit`; store `hit_rate_limit` | `test_rate_limit`, `test_rate_limit_counts_per_window` |
| Responder sign-in (PBKDF2 + HMAC token, 8 h) | Implemented | `app/services/auth.py` | `test_login_failures`, `test_verify_requires_responder` |
| Verify / reject once, with audit log | Implemented | `routes.py` PATCH `/verify`; store conditional update | `test_review_is_conditional`, `test_reject_and_unknown_incident`, `test_audit_and_delete` |
| Road closures by responders | Implemented | `routes.py` `/closures` | `test_closing_a_road_on_the_route_reroutes`, `test_closures_require_responder` |
| Responder triage queue with priority reasons | Implemented | `app/services/triage.py` | `test_prioritisation_orders_and_explains`, `test_priority_parts_are_bounded` |
| Situation summary (insights), demo excluded | Implemented | `triage.py` `insights` | manual check (Figure 8) |
| Demo data reset | Simulated (labelled demo data) | `app/services/incidents.py` `reset_demo` | `test_demo_reset_seeds_labelled_incidents`, `test_demo_data_exists_only_for_mumbai` |

## Intelligence

| Feature | Status | Evidence (source) | Verified by |
|---|---|---|---|
| Zone disruption score `weights_v2` with breakdown | Implemented | `app/risk/engine.py` | `test_classification_thresholds`, `test_rainfall_raises_risk_and_breakdown_is_additive`, `test_more_rain_never_lowers_any_zone` |
| Overrides for verified / corroborated reports | Implemented | `engine.py` | `test_verified_severe_report_override_and_rejected_ignored` |
| Rain hazard normalisation and stale/unavailable handling | Implemented | `engine.rain_hazard`, `app/services/weather.py` | `test_rain_hazard_normalisation`, `test_rain_outage_is_reported_and_everything_else_works`, `test_cached_rain_goes_stale_when_source_fails` |
| Terrain susceptibility | Implemented (computed offline) | `pipeline/build_citypack.py` | values present in every `zones.json` |
| Evidence: hazard, freshness, corroboration, duplicates, confidence | Implemented | `app/risk/evidence.py` | `test_freshness_lowers_the_relevance_of_older_reports`, `test_corroboration_counts_distinct_people_not_repeat_submissions`, `test_incompatible_depths_do_not_corroborate` |
| Road-segment association (≤ 60 m) | Implemented | `evidence.associate` | `test_report_is_linked_to_its_road_and_not_to_distant_ones` |
| Road condition codes 0–4 | Implemented | `engine._segment_risk` | `test_verified_report_blocks_nearby_road_for_driving`, `test_unverified_report_penalises_without_blocking` |
| Machine-learning prediction (XGBoost) | Planned (evaluated, not used) | — | — |

## Routing, shelters and simulation

| Feature | Status | Evidence (source) | Verified by |
|---|---|---|---|
| A* routing, 3 strategies, de-duplication | Implemented | `app/routing/router.py` | `test_astar_matches_dijkstra_cost`, `test_route_figures_match_the_graph` |
| Route comparison and generated explanation | Implemented | `router._compare`, `router._explain` | `test_closure_on_recommended_route_is_avoided_and_explained`; Figure 13 |
| Shelter ranking with exclusions and reasons | Implemented | `app/shelters/ranking.py` | `test_shelter_ranking_reflects_known_information`, `test_shelter_ranking_responds_to_overrides` |
| Verified shelters with capacity | Planned | candidate sites only | — |
| Scenario simulator (rain, reports, closures) | Simulated (by design) | `app/api/scenario.py`, `app/services/state.py` | `test_simulation_updates_zones_and_is_labelled`, `test_scenario_leaves_live_state_intact`, `test_scenario_validation` |
| Walking on footpaths | Planned | walking uses the road network | — |
| Live traffic | Planned | — | — |

## Geography

| Feature | Status | Evidence (source) | Verified by |
|---|---|---|---|
| National registry: 36 states/UTs, 787 districts, 498 cities | Implemented | `pipeline/build_india_registry.py`, `data/india/registry.json`, `app/data/india.py` | `test_every_state_and_ut_is_registered` |
| Location search with state disambiguation | Implemented | `india.search`, `features/geo/LocationBar.tsx` | `test_location_search_is_disambiguated_by_state` (8 cities), `test_operational_region_is_ranked_first` |
| State / district browser | Implemented | `LocationBar.tsx` `StateBrowser` | manual check |
| Live rainfall at any point in India | Implemented | GET `/weather` | `test_weather_uses_the_selected_coordinates` |
| Reports anywhere in India (base places) | Implemented | POST `/incidents` | `test_report_outside_operational_regions_goes_to_its_city` |
| Mumbai region (Full) | Implemented | `data/citypack/mumbai-pilot` | all Mumbai tests; e2e 11/11 |
| Chennai region (Partial: no cited history) | Partial | `data/citypack/chennai-south` | `test_local_route_uses_the_regions_own_graph[chennai-south]`, `test_closed_road_is_avoided_in_another_city` |
| Bengaluru region (Partial: no cited history) | Partial | `data/citypack/bengaluru-southeast` | `test_local_route_uses_the_regions_own_graph[bengaluru-southeast]` |
| Region isolation (reports, closures, shelters) | Implemented | `app/services/store.py` keys | `test_reports_stay_in_their_own_region`, `test_closures_and_shelters_are_regional` |
| Coverage classes computed from data | Implemented | `app/services/coverage.py` | `test_coverage_classes_are_honest` |
| Refusal of intercity / no-network routes | Implemented | `routes._check_route_coverage` | `test_unsupported_routes_are_refused_not_invented` |
| Intercity routing | Planned | — | — |
| Boundary polygons | Not planned (Survey of India boundaries; boxes only) | — | — |

## Platform

| Feature | Status | Evidence (source) | Verified by |
|---|---|---|---|
| DynamoDB store (single table, TTL, conditional writes) | Implemented | `store.DynamoStore` | 8 moto tests in `test_dynamo_store.py` |
| Lambda handler and package | Implemented | `app/handler.py`, `deploy.build_lambda_zip` | `scripts/check_lambda_package.py` 8/8 |
| CloudFormation stack (table, role, Lambda, URL, logs, alarm) | Configured | `infrastructure/template.yaml` | not deployed |
| Amplify Hosting deployment | Configured | `infrastructure/deploy/deploy.py` | not deployed |
| Live end-to-end check after deployment | Configured | `deploy.py` → `scripts/e2e_journey.py` | e2e passes locally (11/11) |
| CI on GitHub Actions | Implemented | `.github/workflows/ci.yml` | runs pytest, package check, frontend checks |
| Public live URL | Planned (pending deployment) | — | — |

## Not available as screenshots

- AWS console views of deployed resources: none exist yet, because the stack has not been deployed.
- A live production URL: none yet.
