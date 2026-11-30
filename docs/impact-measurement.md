# Measuring NIVARA's effect

This page separates what the prototype measures today from what a real pilot would need to measure. Nothing here claims a real-world outcome.

## What the prototype measures now

These figures come from stored records and live computation. They are shown in the app or returned by the API.

| Area | Measure | Where |
|---|---|---|
| Route efficiency | Extra distance and time of the recommended route vs. the shortest route | Route tab → "Recommended vs. shortest"; `comparison` in `/routes` |
| Route efficiency | Deep-water stretches, reported stretches and high-risk road avoided; road closures avoided compared with the most direct path | same |
| Information quality | Reports awaiting a check, verified, rejected, stale, corroborated; share placed on a mapped road | Overview → "Right now"; `/insights` |
| Incident operations | Median minutes from report to review, number reviewed | `/insights` |
| Shelters | Candidate sites, how many have known capacity, how many are verified | `/insights`, shelter cards |

Demo-seed reports are excluded from report and road figures. Zone levels on the map include them.

### Example measured in the prototype (simulation)

In the "Very heavy" simulation (75 mm/h, six simulated knee-deep reports), driving from Dadar East to Kurla:

| | Shortest | Recommended |
|---|---|---|
| Distance | 7.0 km | 10.7 km |
| Time | 16.6 min | 19.8 min |
| Average flood risk on route | 40% | 22% |
| Stretches with confirmed deep water | 2 | 0 |
| High-risk road | 1.7 km | 0 m |

That's a simulated scenario, computed by the real engine. It shows what the system does, not what would happen on a real flooded day.

## What a real pilot should measure

| Question | Measure | How |
|---|---|---|
| Does NIVARA find affected roads faster? | Minutes from the first report on a road to that road showing as affected | Report and road-condition timestamps |
| Does it shorten route-finding? | Time for a user to find an alternative route, with and without NIVARA | Timed task study with commuters |
| Are reports accurate? | Share of road-condition reports matching ground checks; false-report rate | Responder verification outcomes, spot checks |
| How fast is verification? | Median and 90th-percentile report-to-review time | Already logged (`reviewedAt − createdAt`) |
| Do routes reduce exposure? | Length of verified flooded road on recommended vs. shortest routes | Replay of stored reports against route requests |
| Is the score meaningful? | How well zone scores match verified reports during monsoon events | Calibration against the accumulated verified reports |

A pilot would need a ward partner, responder accounts for its staff, and at least one monsoon season of verified reports before any claim about real-world impact could be made.
