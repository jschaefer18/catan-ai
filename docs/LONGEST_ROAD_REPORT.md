# Conditional Longest Road strategy

The pre-strategy player, including goal-aware discarding, is retained in
`benchmarks/players/before_longest_road.py`. The historical discard benchmark
now imports that snapshot. Older players continue using the original
development-card road scorer; only the new player opts into the road-planning
hook. The engine and opening strategy are unchanged.

## Policy

- Require nominal production of at least **three dice pips each of wood and
  brick** (3/36 expected cards of each per roll) for a paid road race. Cities
  count twice. This is a modest supply gate, not a predicted build time. It
  does not count hypothetical trades/ports as production or model robber duration.
- Consider nearby races: the selected cautious variant uses a two-length-unit
  gap to the award; the wider experimental variant uses three. A possible
  connection between existing segments can bypass this gap filter because one
  road can add several units of continuous length. Require an existing route of
  at least length two.
- Use copied boards and the engine's legal-placement/road-length calculations
  to compare sequences of **up to two roads**, bounded by road pieces and the
  cards actually in hand. Respect enemy roads and blocking settlements. Favor
  paths that extend the continuous route or connect segments, rather than
  treating every additional road as extra continuous length.
- Prefer a fully affordable capture of the award, with fewer required roads,
  then greater route length and settlement-expansion value. A capture may spend
  wood/brick otherwise reserved for a future settlement. Other race extensions
  require surplus beyond the current building goal.
- Build already-funded settlements/cities first, except when a reachable
  capture supplies the two points needed to win. That winning capture also
  bypasses the recurring-income gate: the required cards are already in hand.
- Once holding the award, spend on defense only when a rival is within one
  road; use surplus to extend the lead by one. Stop dedicated defense when the
  lead is secure. Ordinary settlement expansion may still build roads.
- In qualifying races, add a small continuous-length bonus to ordinary
  expansion scoring, while retaining settlement-site value.
- Free Road Building placements do not need recurring income. Prefer an
  affordable-in-pieces award capture, and allow playing the card for that
  purpose even when it opens no valuable settlement site. Respect whether one
  or two free placements remain.

The policy reevaluates after every placement. It does not reserve a future
road budget in trading/discarding, search opponent replies, predict future
settlement cuts, or plan a road network across many turns. All decision inputs
are our hand/points and public board information.

## Screening

An exploratory 100-game-per-policy screen on seeds 10000–10099 preceded fixes
for connecting separate segments, the final free-road budget, and immediate
winning captures. Wins were 55 baseline, 54 cautious, 55 wider. Those preliminary
results are not results for the final implementation.

The completed policy was screened on fresh seeds 11000–11099:

| Policy | Wins / 100 | Average VP | Held Longest Road at finish |
| --- | ---: | ---: | ---: |
| Baseline | 54 | 8.54 | 2 |
| Cautious | 54 | 8.59 | 34 |
| Wider | 54 | 8.48 | 35 |

The **cautious policy was selected before validation**, using its narrower
race threshold and higher screening average VP among tied win counts. A screen
of this size does not establish a win-rate improvement.

## Validation design

500 fresh games per policy on seeds 12000–12499, against three
ValueFunctionPlayers, normal engine action ordering, Python hash seed 0, four
workers. Every chosen action is checked for legality; exceptions fail the run.
No strategy thresholds are tuned on these validation outcomes.

Matching seeds give matching initial maps/seats. Strategies consume randomness
differently afterward, and native action ordering can vary across processes
despite Python's hash seed. These are sampled results for this matchup, not an
exact replay guarantee or evidence about every opponent population.

## Fresh-seed validation results

| Policy | Wins / 500 | Win rate | 95% Wilson interval | Average VP | Held Longest Road at finish | Average longest route |
| --- | ---: | ---: | --- | ---: | ---: | ---: |
| Previous AI | 242 | 48.4% | 44.0–52.8% | 8.428 | 28 (5.6%) | 3.71 |
| Cautious Longest Road | 292 | **58.4%** | 54.0–62.6% | **8.626** | **199 (39.8%)** | **5.12** |

Observed win-rate improvement: **10.0 percentage points**. The approximate
paired 95% interval is **6.0–14.0 points**, calculated using the sample standard
error of per-seed win-indicator differences. The new policy alone won 79 paired
seeds; the previous policy alone won 29. This supports improvement in this
matchup. The previous discarding report's 56.0% used different seeds; the
simultaneous 48.4% control above is the appropriate comparison.

Both policies completed all 500 games without exceptions, illegal decisions,
or turn-limit outcomes. Initial seats 0–3 occurred 113, 134, 115, and 138 times
for each policy. The two screens plus validation completed **1,600 games**.

The strategy built 3,395 roads versus 3,069, while building fewer settlements
(1,935 versus 2,013, including setup) and cities (946 versus 1,045). It held
Largest Army slightly less often (268 versus 278). This is an intentional
alternative route to points, not an improvement in every individual metric.
The experiment evaluates the combined policy; it does not isolate each rule's
causal contribution.

Mean full-game runtime was approximately 0.372 seconds versus 0.356 seconds
in this four-worker run (about 4% higher). This includes all players, and is
not a controlled per-decision speed benchmark.

The cautious policy (`road_race_gap = 2`) is the default. **103 tests pass**,
including continuity versus branches, connecting separate segments, rival ties,
enemy settlement cuts, income gates, piece limits, the final free-road budget,
settlement reservations, funded-building priority, immediate winning capture,
and Road Building card integration. The ordinary evaluator also passed a
three-game-per-policy smoke check against the new frozen baseline.

## Reproduce

From `catan-ai`:

```sh
.venv/bin/python -m unittest discover -s tests
PYTHONHASHSEED=0 .venv/bin/python -m benchmarks.longest_road \
  --games 100 --seed 11000 --output results/longest-road-final-screen.json
PYTHONHASHSEED=0 .venv/bin/python -m benchmarks.longest_road \
  --games 500 --seed 12000 --policies baseline cautious \
  --output results/longest-road-validation.json
```

Raw per-game results are generated under ignored `results/`. Source, the frozen
baseline, tests, and this report are intended for version control.
