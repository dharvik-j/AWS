# JalRakshak — Idea brief

**From flood detection to safer decisions.**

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

1. **Map:** a dark command-style map of the pilot corridor (Dadar · Sion · Kurla · BKC) with 210 zones, 9,264 real road segments, reports, closures, candidate shelters and cited historical flooding spots.
2. **Report:** a citizen picks a spot, chooses depth with body-height pictograms (ankle / knee / waist / above waist) and submits. It appears immediately as *unverified*.
3. **Verify:** a signed-in responder verifies or rejects it; verified reports weigh more and can mark nearby roads impassable.
4. **Score:** every zone gets an explainable 0–100 disruption index from rainfall, terrain, flood history and reports, with a confidence level and its sources.
5. **Route:** an A* route engine trades a little time for lower flood exposure, removes closed and verified-impassable roads, and explains the choice against the flood-blind fastest route.
6. **Shelter:** nearby sites are ranked by reachable travel time, the site's own risk, route exposure, capacity and data confidence — unknown capacity stays "unknown".
7. **Simulate:** the same engine runs on hypothetical rain, reports and closures, clearly marked SIMULATED.

## What is new

- **Flood-aware, mode-aware routing:** knee-deep water blocks a road for cars but not for pedestrians; underpasses get a rain penalty; flyovers a reduced risk.
- **Provenance on everything:** LIVE, COMMUNITY REPORTED, VERIFIED, SIMULATED, STALE, UNAVAILABLE — never a silent substitution.
- **Explainability by design:** every number on screen can be traced to its inputs.
- **Same engine for live and simulation:** the demo is computation, not animation.
- **A path to real ML:** verified reports become the labelled street-level dataset Indian cities lack today. We deliberately did not ship an ML model trained on invented labels.

## Potential impact (what we would measure)

We have not run a field pilot, so these are metrics to track, not results:

- Time from a citizen report to responder verification.
- Share of route requests where the recommended route avoids verified impassable segments that the fastest route would cross (in our simulated "very heavy rain" scenario, the fastest Dadar East → Kurla drive crosses 2 such segments; the recommended route crosses 0).
- Number of verified reports per monsoon event per ward — the dataset for calibration.
- Reports submitted from low-end phones on slow connections (the app needs no login; about 140 KB of gzipped JavaScript plus the pilot's road geometry).

A city pack per city means the same engine can serve other flood-prone corridors — Chennai, Guwahati, Patna — once OpenStreetMap roads and local history are packaged.

## Limitations

The index is an uncalibrated prototype, not a flood probability; rainfall is model data shared across the pilot; elevation is 90 m; shelters are unverified candidate sites; the app is decision support, not an official warning service.
