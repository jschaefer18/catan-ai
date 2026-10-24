# Dynamic building goals

The previous development-card AI is retained in
`benchmarks/players/before_goals.py`. It still uses fixed settlement-first goals,
with the previously selected aggressive development-card policy. Opening, road
scoring, and the development-card helper remain shared and unchanged. The
historical development experiment imports this frozen player so that new goal
changes do not silently alter its old policy definitions.

## Behavior

The dynamic player reevaluates its building goal for each decision. It considers
only reachable settlement sites with pieces available and existing settlements
that can be upgraded while a city piece remains. If neither is possible, there
is no building goal. All policies prefer an already-funded building over an
unfunded building.

The goal supplies the resource reservations for trading and the shortage vector
for Year of Plenty and Monopoly. When both a settlement and city can be built,
the chosen building type takes priority. Within each type, the existing site
scoring selects the location. The AI reevaluates after trades, card plays, and
builds rather than keeping a stale goal for the rest of the turn.

Each new settlement or city upgrade adds **one point**. A city upgrade adds one
additional copy of that site's production; counting two would double-count the
settlement's existing production. Production is measured in dice pips (expected
cards per roll multiplied by 36). Settlement diversity adds one pip per newly
produced resource type.

## Variants screened

- **Closest:** Minimize missing cards; break ties by incremental production.
- **Productive:** Maximize `(point value + production pips + diversity) /
  (1 + missing cards)`. The point value rises from 12 to 36 when we are within
  two points of winning, using only our own actual points.
- **Income:** Use the same benefit but replace the denominator with
  `1 + 3 * sum(shortage / (1 + own production pips))`. This is a relative
  availability heuristic, not an estimate of actual turns or a simulation of
  trades. Existing cities count twice in our resource income.
- **Protected:** Productive goals, plus defer development-card purchases when
  the selected building is no more than one resource card short. Trade toward
  that building or save instead. Other development-card behavior is retained.

No variant reads opponents' private hands or victory-point cards. The current
scope does not plan multi-road building sequences or value future ports.

## Screening: seeds 3000–3099

100 games per variant against three ValueFunctionPlayers, using normal engine
action order and Python hash seed 0:

| Policy | Wins | Average VP | City builds | Settlement builds | Development cards bought |
| --- | ---: | ---: | ---: | ---: | ---: |
| Previous AI | 44 | 8.18 | 211 | 365 | 555 |
| Closest | 44 | 8.38 | 232 | 371 | 558 |
| Productive | 42 | 8.39 | 234 | 372 | 572 |
| Income | 43 | 8.31 | 219 | 366 | 542 |
| Protected | 47 | 8.17 | 284 | 391 | 331 |

Settlement counts include the two setup settlements per game. Protected and
Closest were selected for fresh-seed validation before viewing its outcomes.
The small screening differences alone do not establish an improvement.

## Evaluation method

`benchmarks.goals` checks every chosen action for legality and records per-game
wins, VP, seat, action counts, Largest Army, runtime, and turn-limit outcomes.
Exceptions fail the run. Matching seeds provide matching initial boards and
shuffled seats; strategies consume random draws differently thereafter.

The first validation uses seeds 4000–4499, 500 games each for the previous AI,
Closest, and Protected. Individual win-rate intervals use the Wilson method.
Paired differences, when reported, use the sample standard error of the
per-seed win-indicator differences and a normal 95% interval.

As with development-card experiments, native action ordering can vary across
processes even with a fixed Python hash seed. This is a limitation of exact
replay; results are sampled performance against these particular opponents.

## First validation: seeds 4000–4499

| Policy | Wins / 500 | Win rate | Average VP |
| --- | ---: | ---: | ---: |
| Previous AI | 251 | **50.2%** | **8.394** |
| Closest | 232 | 46.4% | 8.304 |
| Protected | 202 | 40.4% | 8.118 |

Both tested candidates regressed. Closest's paired difference was -3.8 percentage
points (approximate 95% interval -7.57 to -0.03); Protected's was -9.8 points
(-14.51 to -5.09). All 1,500 games completed legally without turn limits.
Protected bought 1,830 development cards versus 2,795 for the previous AI and
held Largest Army in 156 games versus 283. Its increased city count (1,411 versus
1,073) did not compensate for the lower win rate. Neither is selected as tested.

## Refinement

Code inspection identified an interaction: the old policy allowed expansion
roads while saving for a city because its city goal implied no reachable
settlement site. Dynamic goals invalidate that assumption. New variants avoid
extra expansion roads while a settlement site is already open. Original variants
retain the old behavior behind `expand_with_open_site` for experiment replay.

The new screen uses fresh seeds 5000–5099:

- **Productive-safe:** Productive goals with the corrected road condition.
- **Expansion:** The corrected road condition and a 1.5 multiplier on settlement
  benefit to retain the value of expansion and resource diversification.
- **Conservative:** The corrected road condition and a two-card preference for
  settlement goals. A city needs at least a two-card shortage advantage to
  compete; equal adjusted scores use production as the tie-breaker. An already
  funded building still beats an unfunded one.

All refined variants keep the successful aggressive development-card purchasing
policy; they do not protect a near-term building from those purchases. New
validation seeds are reserved so these refinements do not reuse the failed
validation set as their final performance estimate.

## Refined results and selected default

| Second screen, seeds 5000–5099 | Wins / 100 | Average VP |
| --- | ---: | ---: |
| Previous AI | 51 | 8.10 |
| Productive-safe | 46 | 8.07 |
| Expansion | 49 | 8.03 |
| Conservative | 51 | 8.03 |

Conservative was selected for final validation before examining seeds 6000–6499.

| Final validation | Wins / 500 | Win rate | 95% Wilson interval | Average VP |
| --- | ---: | ---: | --- | ---: |
| Previous AI | 231 | 46.2% | 41.9–50.6% | 8.308 |
| Conservative dynamic goals | 235 | 47.0% | 42.7–51.4% | 8.316 |

The observed difference is **+0.8 percentage points**. Its approximate paired 95%
interval is **-2.0 to +3.6 points**, so **no reliable win-rate improvement is
established**. The new policy alone won 28 paired seeds, and the old policy alone
won 24. These results also do not prove equivalence or rule out a small regression.
Seats 0–3 occurred 113, 152, 117, and 118 times for each policy. Both completed all
500 games without illegal actions, exceptions, or turn-limit outcomes.

The selected default is `goal_policy = 'conservative'`,
`protect_close_goal = False`, and `expand_with_open_site = False`. It implements
the requested dynamic choice while retaining a strong settlement preference and
aggressive development-card purchasing. The broader policies were rejected.
The conservative policy does not use the experimental point-value weighting;
it compares shortages, gives settlements a two-card preference, and uses
incremental production to break adjusted-score ties. Funded buildings retain
priority. Thus it switches to cities selectively, rather than maximizing the
production formula used by the broader variants.

Across both screens and both validation stages, **3,400 games** were completed,
with legality checks and no turn-limit games. All **74 tests pass**, covering
goal switching, piece limits, incremental city production, trade/card alignment,
near-victory weighting in experimental modes, and the road-expansion interaction.
The selected default also passed the ordinary evaluator's smoke check.

These results are specific to three ValueFunctionPlayer opponents. The final
46.2% control and earlier 50.2% control use different seed samples; comparisons
must be made within each experiment, not between those percentages.

## Reproduce

From `catan-ai`:

```sh
.venv/bin/python -m unittest discover -s tests
PYTHONHASHSEED=0 .venv/bin/python -m benchmarks.goals \
  --games 100 --seed 3000 --policies baseline closest productive income protected \
  --output results/goals-screen.json
PYTHONHASHSEED=0 .venv/bin/python -m benchmarks.goals \
  --games 500 --seed 4000 --policies baseline closest protected \
  --output results/goals-validation.json
```

Refinement and final validation:

```sh
PYTHONHASHSEED=0 .venv/bin/python -m benchmarks.goals \
  --games 100 --seed 5000 --policies baseline productive-safe expansion conservative \
  --output results/goals-refinement-screen.json
PYTHONHASHSEED=0 .venv/bin/python -m benchmarks.goals \
  --games 500 --seed 6000 --policies baseline conservative \
  --output results/goals-final-validation.json
```

The ordinary evaluator now defaults to `--baseline before-goals`. Raw experiment
JSON remains in ignored `results/`; code, tests, snapshots, and this report are
kept in source control.
