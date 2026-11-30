# Evidence, road intelligence and routing

NIVARA doesn't just show where people reported flooding. It weighs each report, links it to the roads it describes, and lets that evidence — not just its existence — shape routes and the responder queue. Everything below is implemented in `backend/app/risk/evidence.py`, `backend/app/risk/engine.py`, `backend/app/routing/router.py` and `backend/app/services/triage.py`, and covered by `backend/tests/test_intelligence.py`.

All constants are prototype choices made to be explainable. None of them is calibrated against observed floods.

## 1. Every report gets two separate measures

| Measure | What it means | Source |
|---|---|---|
| **Hazard** (0.3–1.0) | How disruptive the reported water would be | Reported depth: ankle 0.3 · knee 0.6 · waist 0.85 · above waist 1.0 |
| **Confidence** (0–1) | How far the information can be trusted right now | The additive factors below |

A deep but unchecked report has high hazard and low confidence. It raises a road's risk but never closes it.

### Confidence factors (shown to responders with their points)

| Factor | Points |
|---|---|
| Checked by a responder | 0.55 |
| Public report, not yet checked | 0.15 |
| Each other person who reported the same situation (max 2) | +0.12 each |
| Freshness | up to 0.10 (× freshness) |
| Location on a mapped road (≤ 25 m) / near one (≤ 60 m) | 0.06 / 0.03 |
| Includes a description | 0.05 |

Levels: High ≥ 0.7, Medium ≥ 0.4, Low otherwise. Confidence is **not** a probability that flooding exists.

## 2. Freshness

```
freshness = 0.5 ^ (age_hours / half_life)
half_life = base × (1 + 0.25 × (depth − 1)) × (1 + 0.25 × min(corroborating, 2)) × category factor
base      = 6 h if checked by a responder, 3 h if not
category  = 0.75 for drain overflow (tends to clear faster), 1 otherwise
```

A report is **stale** when freshness falls below 0.25 (older than two half-lives). Stale reports still appear, labelled, but a stale verified report no longer blocks a road. After 24 hours a report is ignored entirely. Freshness says how relevant a report still is; it does not prove a road has drained.

## 3. Corroboration and duplicates

Two reports describe the same situation when they are within **150 m**, within **3 hours** of each other, have compatible categories (waterlogging / road impassable / drain overflow) and depths no more than one step apart. Linked reports form a cluster.

- **Corroborating reporters** = distinct people in the cluster other than the reporter (identified by a daily-rotating salted hash of the connection, never stored raw).
- **Repeat submissions** from the same person are counted separately and add nothing.

## 4. Road association

A report is linked to the nearest mapped road segment, plus any segment within 15 m of that distance, and never to anything more than 60 m away. A report beside a single road affects that road only; a report at a junction can affect the roads meeting there. Reports further than 60 m from any road are kept but marked "not close to a mapped road" and don't affect routes.

## 5. Road condition and risk

Each road segment gets a condition, strongest first:

| Condition | Rule | Effect on routes |
|---|---|---|
| Closed | A responder closed it | Removed for every route |
| Confirmed deep water | Fresh verified report, knee-deep or worse | Removed for driving; waist-deep or worse also for walking |
| Flooding reported, checked | Verified report (shallower, or stale) | Raises risk |
| Flooding reported, unchecked | Unverified report | Raises risk in proportion to its trust |
| No recent reports | — | Risk comes from the zone score only |

Segment risk ρ = the larger of (zone score ÷ 100) and each linked report's **influence = hazard × trust × freshness**, where trust is 1 for verified reports and 0.25 + 0.75 × confidence otherwise. Underpasses add 0.25 × rain hazard; bridges and flyovers multiply by 0.3.

`GET /api/v1/roads/{segmentId}` returns all of this for one road, including its linked reports and their ages.

## 6. Route strategies

| Strategy | Cost per road | Flood blocks |
|---|---|---|
| Shortest distance | length | no (closures only) |
| **Recommended (balanced)** | travel time × (1 + 4ρ²) + 60 s per underpass while raining | yes |
| Lowest reported disruption | travel time × (1 + 25ρ²) + underpass penalty | yes |

All three use A* with an admissible straight-line heuristic. A route is only shown if it shares less than 90% of its length with the recommended one.

Each route reports its evidence: stretches with checked and unchecked reports, linked reports, distance with no recent information, and an information level:

- *Route information incomplete* — live rainfall unavailable.
- *Passes N stretches with reported flooding* — and how many are unchecked.
- *No reports on this route, but X km runs through high-risk zones. Conditions not verified.*
- *No reported disruption on this route. Conditions are not verified.*

The comparison against the shortest route (extra distance and time, deep-water and reported stretches avoided, high-risk road avoided, road closures avoided compared with the most direct path) is computed, and every explanation sentence is generated from those numbers.

## 7. Responder triage

Unverified reports are ranked by an additive priority score (max 95):

| Part | Points |
|---|---|
| Depth | 35 × depth ÷ 4 |
| Freshness | 20 × freshness |
| Corroborating reporters | 15 × min(1, n ÷ 2) |
| Road importance (trunk/primary 15, secondary 10, tertiary 6, other 3) | 0–15 |
| Within 300 m of a candidate shelter | 10 |

Bands: High ≥ 60, Medium ≥ 35, Low otherwise. Each report gets a sentence built from these parts, e.g. "Medium priority: Knee-deep water reported 16 min ago on Swami Shri Vallabhdas Road (a local road); 276 m from a candidate shelter." The queue also separates stale, verified and rejected reports, and every review is stored with the responder's account name, time and note.
