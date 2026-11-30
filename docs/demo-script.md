# Demo script (3 minutes)

Everything here is a real feature of the build. Run it on the live site with two browser tabs: the public app, and the same app signed in on the Responder tab.

## Two minutes before

1. Responder tab → **Reset demo data**, so the six demo reports have fresh times.
2. Open `/health` on the API once so the Lambda is warm.
3. If a simulation is open, Simulate → **Back to live**. Set the Route tab to **Drive**.
4. Phone on the Report tab, hotspot on, and a screen recording of this run on the laptop in case the venue Wi-Fi fails.

## The run

**0:00 – 0:25 · The problem**
*Open the app: it starts on the map of India with three region markers. Click Mumbai, then the grey diamond at Hindmata.*

> "Every monsoon the same streets in Mumbai go under — Hindmata, Gandhi Market, Sion. These diamonds link to news reports from 2022 to 2025. A city-wide rain alert doesn't tell you which of these roads to avoid tonight. The purple dots are our demo data, and the app labels them as demo everywhere."

**0:25 – 0:55 · Someone reports flooding**
*On the phone: Report → Pick on map → a road near Sion → Knee-deep → Send report. On the laptop, the amber dot appears. In the responder tab: Verify.*

> "No account, no phone number — just where and how deep. It shows up straight away, marked unverified. Once a responder checks it, the zone goes to High and the roads next to it turn red for cars. For someone on foot, knee-deep water is slow but passable, so it doesn't block walking routes."

**0:55 – 1:20 · What if it rains harder?**
*Simulate → Start simulation → Very heavy.*

> "This is a simulation — the banner and the dashed border say so. It runs the same scoring as the live view. Rain counts for more in low-lying zones, so those turn first. Click any zone and it shows exactly which factors gave it that score."

**1:20 – 2:00 · Routing around it**
*Route → Dadar East to Kurla. Point at the two cards. Then Simulate → Close roads on the map → tap a road on the cyan route → back to Route.*

> "The shortest route goes through two stretches with confirmed deep water. Ours is 3.8 km and about three minutes longer and avoids them, and the card says exactly that. Now I'll close a road on our route — it re-plans around it straight away. Under the hood that's A* over about nine thousand OpenStreetMap road segments, with flood risk added to each road's travel time."

**2:00 – 2:30 · Where to go**
*Shelters → From route start. Expand the first card. Route here.*

> "These are ranked by how long it takes to reach them without crossing flooded roads, and whether the site itself is in a risky zone. We don't know their capacity, so the app says 'unknown'. They're schools and community centres from OpenStreetMap — candidate sites, not official shelters."

**Optional, if time allows · Beyond Mumbai**
*Search "Chennai" → open the Chennai region (Partial). Then search "Hyderabad" → its panel says Base map only, with live rainfall.*

> "The same code runs Chennai and Bengaluru from their own road networks. Chennai is marked Partial because we don't have cited flood history there yet. Anywhere else in India you get live rainfall and can report flooding, and the app says plainly that there's no road network yet. Adding a city is one pipeline run, not a code change."

**2:30 – 3:00 · How it's built**
*Show the architecture diagram in the README, then a request id in the network tab.*

> "The website is on Amplify. The API is one Python Lambda behind a Function URL, and every report and verification goes into DynamoDB — all in the Mumbai region, with no servers running when nobody's using it. We didn't train a model, because there's no labelled street-level flood data for Mumbai. Every verified report we collect is a step towards that dataset."

## Questions we expect

- **How accurate is the score?** We haven't calibrated it yet. It's a transparent rule set, it shows its confidence, and every number traces back to its inputs. Verified reports are how we'd calibrate it.
- **Why no machine learning?** No open, labelled dataset of street-level flooding exists for Mumbai. Training on labels made from our own rules would just copy the rules.
- **How do you know a report is true?** We don't assume it is. Each report has a confidence score you can expand: checked or not, how many other people reported it, how old it is, how precisely it's placed. Unchecked reports only slow a route down; only a responder-checked report can close a road.
- **What about fake reports?** Each connection can only send a few reports in a short time. Unverified reports count for less and never close a road, and a responder can reject them.
- **Why Lambda and DynamoDB?** Monsoon traffic comes in bursts, it costs nothing when idle, and every lookup is by key.
- **Can it work in another city?** It already does: Chennai and Bengaluru run on their own OpenStreetMap road networks with no code changes. A new city is a config file and one pipeline run (docs/region-onboarding.md).
- **Is all of India covered?** Every state, district and city is searchable, with live rainfall and reporting. Flood intelligence — zones, routes, shelters — exists in three areas so far, and the app labels each place with what it has.
