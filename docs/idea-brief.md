# NIVARA — Idea brief

**Intelligence for safer cities.**

## The problem

Every monsoon, the same Mumbai streets go under water: Hindmata in Dadar, Gandhi Market at King's Circle, the stretch near Sion, the tracks between Sion and Kurla. Press coverage from 2022 to 2025 documents these spots flooding again and again despite drain works. During a downpour, people do not lack weather information — they lack a street-level answer to three questions:

1. Which roads near me are waterlogged or likely to be?
2. Is there a way through that avoids them?
3. If I need shelter, which nearby place is reachable and sensible?

Rain alerts cover the whole city. Waterlogging reports are scattered across WhatsApp groups and social media. Navigation apps optimise for time and happily route a two-wheeler into a flooded underpass.

## Who it is for

| User | Need |
|---|---|
| Commuters and residents (on foot or in vehicles) | See affected roads, get a lower-exposure route, find a reachable shelter |
| Citizens at a flooded spot | Report depth in under a minute, without an account or phone number |
| Ward control rooms, NGO and RWA volunteers ("responders") | Verify or reject reports, close roads, keep the picture accurate |
| Planners and demo audiences | Explore "what if 90 mm/h hits this corridor?" safely |

## How it works

1. **Map:** a map of the pilot corridor (Dadar · Sion · Kurla · BKC) with 210 zones, 9,264 real road segments, reports, closures, candidate shelters and cited historical flooding spots.
2. **Report:** a citizen picks a spot, chooses depth with body-height pictograms (ankle / knee / waist / above waist) and submits. It appears immediately as *unverified*.
3. **Verify:** a signed-in responder verifies or rejects it; verified reports weigh more and can mark nearby roads impassable.
4. **Score:** every zone gets an explainable 0–100 disruption index from rainfall, terrain, flood history and reports, with a confidence level and its sources.
5. **Route:** an A* route engine trades a little time for lower flood exposure, removes closed and verified-impassable roads, and explains the choice against the flood-blind fastest route.
6. **Shelter:** nearby sites are ranked by reachable travel time, the site's own risk, route exposure, capacity and data confidence — unknown capacity stays "unknown".
7. **Simulate:** the same engine runs on hypothetical rain, reports and closures, clearly marked SIMULATED.

## What's different

The combination matters more than any single algorithm (A*, additive scoring and time decay are all standard): reports are weighed as evidence, that evidence is attached to specific roads, and routes, zone scores and the responder queue all read from the same evidence.

- **Trust-aware reports:** each report has a hazard and a separate, explained confidence score; reports fade with time, become stale, and repeat submissions aren't double-counted.
- **Road-level intelligence:** reports are linked to the actual road segments they describe, so every road has a condition you can inspect.
- **Responder triage:** unverified reports are ranked by an explainable priority, so the most important ones get checked first.

- **Routes that know about water:** knee-deep water closes a road to cars but not to people walking; underpasses are treated as riskier in rain and flyovers as safer.
- **Every item says where it came from:** live, reported, verified, simulated or demo, stale or unavailable. If live rain can't be fetched, the app says so instead of quietly showing something else.
- **Scores you can check:** click a zone and you see exactly how much rain, terrain, past flooding and reports each added.
- **The simulator runs the real calculations:** what you see in a simulated storm is computed, not a pre-made animation.
- **Honest about ML:** we didn't ship a model, because there's no labelled street-level flood data to train one on. Each verified report is a record of where and how deep the water was — the dataset a model would need.

## Potential impact (what we would measure)

We have not run a field pilot, so these are metrics to track, not results:

- Time from a citizen report to responder verification.
- Share of route requests where the recommended route avoids verified impassable segments that the fastest route would cross (in our simulated "very heavy rain" scenario, the fastest Dadar East → Kurla drive crosses 2 such segments; the recommended route crosses 0).
- Number of verified reports per monsoon event per ward — the dataset for calibration.
- Reports submitted from low-end phones on slow connections (the app needs no login; about 140 KB of gzipped JavaScript plus the pilot's road geometry).

A city pack per city means the same engine can serve other flood-prone corridors — Chennai, Guwahati, Patna — once OpenStreetMap roads and local history are packaged.

## Limitations

The index is an uncalibrated prototype, not a flood probability; rainfall is model data shared across the pilot; elevation is 90 m; shelters are unverified candidate sites; the app is decision support, not an official warning service.
