# Adding a region to NIVARA

A new city is a data job, not a code change. The same backend and frontend serve every region; each region is a folder of files plus a config.

## What a region is

| Level | What NIVARA has | Where it comes from |
|---|---|---|
| **India** | Every state/UT, district and city: names, stable ids, centre points, bounding boxes | `data/india/registry.json`, built by `pipeline/build_india_registry.py` from OpenStreetMap |
| **Base place** (any registered city or state) | Search, live rainfall at any coordinate, citizen reports (recorded, shown, no routing) | The registry + Open-Meteo |
| **Operational region** | Road network, 300 m hexagonal risk zones, terrain, waterways, candidate shelters, optional cited flood history — everything else in NIVARA | `data/citypack/<region id>/`, built by `pipeline/build_citypack.py` |

State and district boxes are used to navigate and to guess which state a point is in. NIVARA never draws state or national boundaries; official boundaries are published by the Survey of India.

## Onboarding steps

1. **Register the region.** Create `pipeline/regions/<id>.json`:

   ```json
   {
     "id": "hyderabad-central",
     "name": "Hyderabad — Ameerpet · Begumpet · Khairatabad",
     "city": "Hyderabad",
     "district": "Hyderabad",
     "state": "IN-TS",
     "bbox": [17.39, 78.43, 17.45, 78.49],
     "hexRadiusM": 300,
     "historyFile": null,
     "why": "One sentence on why this area matters for flooding."
   }
   ```

   Use the state code from the registry (`IN-TS`, as in `GET /api/v1/states`), never just a city name — names repeat across states. Keep the box to roughly 50 km² so the graph stays fast in Lambda.

2. **Build the pack** (fetches roads, waterways, places and facilities from OpenStreetMap and elevation from Open-Meteo; cached in `pipeline/.cache/<id>/`):

   ```powershell
   py pipeline/build_citypack.py --region hyderabad-central
   ```

3. **Add flood history (optional).** Create `pipeline/<city>_history.json` in the same shape as `pipeline/history_sources.json` — every spot needs at least one source URL — set `historyFile`, and rebuild. Without it the region is labelled **Partial** and the history factor contributes nothing.

4. **Shelters.** The build lists schools, colleges and community centres from OpenStreetMap as *candidate* sites with unknown capacity. Verified shelters come only from a responder or partner; nothing is invented.

5. **Risk parameters.** The region uses the documented rule set (`weights_v2`, see `docs/evidence-and-routing.md`). These weights are not validated for any city; if a city needs different anchors, record them in its `config.json` and in the docs before changing them.

6. **Check it.** Run `py -m pytest -q` in `backend/` — the multi-region tests route inside every registered region and check isolation — then `py scripts/check_lambda_package.py`.

7. **Activate.** The frontend copies every pack on `npm run dev`/`build`; the deploy script bundles every pack into the Lambda package. Redeploy. The region appears in search, on the India map and in `/api/v1/coverage` with its coverage class.

## Coverage classes

| Class | Meaning |
|---|---|
| Full | Road network, risk zones, cited flood history and candidate shelters |
| Partial | Road network and risk zones; something is missing (listed in `missing`) |
| Base map only | A registered place: search, live rainfall and reports; no flood intelligence |
| Demonstration | Simulated data only (inside the simulator) |
| Unavailable | The region's data couldn't be loaded |

These describe what data NIVARA has, never whether a place is safe.

## Scaling limits and next steps

- Each pack is loaded lazily, once per Lambda container, and graphs are never merged: a route never leaves its region's road network, and intercity routing is refused with an explanation.
- Packs ship inside the Lambda package today (three regions ≈ 0.4 MB zipped). Past a few dozen regions, packs should move to S3 and be fetched on first use per container.
- Reports are partitioned in DynamoDB by region (`INC#<region>`), so one city's traffic doesn't concentrate on another's partition.
