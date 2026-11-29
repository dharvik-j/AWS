# Three-minute demo script

Everything below uses features that exist in the build. Run it on the live URL with two tabs: the public app, and the same app signed in as a responder.

## Before you start (2 minutes before)

1. Responder tab → **Reset to demo state** (fresh, labelled demo reports).
2. Open `/health` on the API once to warm the Lambda.
3. Close any open scenario (Simulate → *Exit to live*); set the Route tab to **Drive**.
4. Phone ready on the **Report** tab; hotspot on; backup screen recording on the desktop.

## Script

| Time | Do | Say |
|---|---|---|
| 0:00–0:25 | Show the live map: zone chips, purple demo reports near Hindmata and King's Circle, grey history diamonds; click a diamond to show the cited article | "Hindmata, Gandhi Market, Sion — the same streets flood every monsoon. Alerts cover the city; nobody tells you which road to avoid. Purple means demo data; we label everything." |
| 0:25–0:55 | Report tab → *Pick on map* → click a road near Sion → **Knee-deep** → Submit. Show the amber marker and the feed entry. Switch to the responder tab → **Verify** | "No login, no phone number. It's unverified until a responder checks it. Verified — the zone jumps to High and nearby roads turn red for cars." |
| 0:55–1:20 | Simulate → **Start simulation** → **Very heavy** (75 mm/h). Point at the zone counts changing | "Same engine, simulated inputs, clearly labelled. Rain is scaled by terrain, so low-lying zones climb first." |
| 1:20–2:00 | Route → Start **Dadar East**, Destination **Kurla**. Show recommended vs fastest card. Simulate → *Close roads on the map* → click a road on the cyan route → Route tab | "The fastest route crosses impassable water; ours adds a few minutes and avoids it. Now close a road on our route — it re-plans immediately around it." |
| 2:00–2:30 | Shelters → *From route start* → open rank 1 reasons → *Route here* | "Ranked by reachable time on the flood-penalised network, the site's own risk and data confidence. Capacity is unknown, so we say unknown. These are candidate sites, not official shelters." |
| 2:30–3:00 | Show the architecture diagram from the README and the request id in the browser network tab (or the CloudWatch log line) | "Amplify Hosting, a Python Lambda behind a Function URL, DynamoDB for every report and verification, all in Mumbai region, no servers. Built for the people who wade through it." |

## Likely judge questions

- **How accurate is the index?** Not calibrated — it's a transparent heuristic with confidence and sources. Verified reports are the dataset to calibrate it.
- **Why not ML?** No labelled street-level flood data exists openly for Mumbai; a model trained on our own rules would be circular.
- **What stops fake reports?** Rate limits, unverified reports weigh less and never block roads, responder verification.
- **Why Lambda + DynamoDB?** Spiky monsoon traffic, zero idle cost, key-based access patterns.
- **How does it scale to other cities?** Run the city-pack builder on another bounding box; the engine is unchanged.
