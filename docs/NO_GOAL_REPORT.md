# Resource planning without an immediate building goal

The previous player is frozen in `benchmarks/players/before_no_goal.py`.
The historical Longest Road experiment imports that snapshot. Resource-goal
hooks in shared development/discard helpers are opt-in, so older players retain
their previous behavior. The engine is unchanged.

## Problem and fix

Previously, when no settlement site was immediately reachable and no settlement
could be upgraded, `build_goal()` returned `None`. That bypassed trading and the
development purchase stockpile check. The AI could finish turns with many brick,
no wood, and no way to spend its resources despite useful bank trades.

The new fallback planner:

1. Finds productive legal settlement sites reachable within **three new roads**,
   while respecting available road/settlement pieces, enemy roads, and enemy
   buildings. Existing roads have zero path cost. Sites are ranked by the
   existing settlement value divided by new-road count plus one.
2. Reserves the **entire route plus settlement cost**: one wood/brick per new
   road, plus one wood/brick/sheep/wheat for the settlement. Builds the next legal
   road when affordable; otherwise uses the existing surplus trading policy.
3. If no route is available, targets the cost of a development card, provided
   cards remain in the bank and fewer than two non-VP development cards are held.
   The previous direct-purchase bypass is removed.
4. Recomputes after every action. Once a settlement site is immediately reachable,
   the ordinary building-goal policy takes over. Existing building goals and
   Longest Road decisions retain priority.

The same resource target guides discarding and resource-gaining development
cards. No-op states with neither a feasible route nor an allowed card purchase
can still end the turn. The policy does not force a trade purely to shrink a
hand, plan farther than three roads, predict opponents' future blocking moves,
or explicitly score future ports. It uses only our cards and public information;
only the **length**, never contents/order, of the development bank is inspected.

## Analyzer changes

`play_analysis.py` now includes:

- Board tile coordinates, numbers, resources, node IDs, and port access nodes.
- Each actor's settlement/city locations, nominal production pips, owned ports,
  reachable settlement sites, remaining road pieces, and played Knight count.
- Explicit reasons for no building goal and the fallback target/cost when present.
- Changes in buildings, ports, and played Knights.
- The **requested action** separately from its random outcome. Buying a card
  now reads `Chosen: BUY_DEVELOPMENT_CARD`, followed by the drawn card as the
  outcome, rather than suggesting the AI selected that card.

JSON schema version 2 stores the request in `action`, the engine's executed
record in `resolved_action`, and the random outcome in `result`. It also stores
board geometry and planning context. These snapshots remain a spectator view,
including private information; they are not passed to the AI as inputs.

## Evaluation design

An untuned screen on seeds 14000–14099, 100 games per policy against three
ValueFunctionPlayers, returned 59 wins for the previous AI and 66 for the new
planner. No policy thresholds were changed after this screen.

Validation uses **500 fresh seeds, 15000–15499, per policy**, normal engine
action order, Python hash seed 0, and four workers. Every player's action is
checked for legality; exceptions fail the experiment. Matching seeds provide
matching initial boards/seats, not identical subsequent random outcomes.
Native action ordering can also vary across processes despite the hash seed.

## Fresh-seed validation results

| Policy | Wins / 500 | Win rate | 95% Wilson interval | Average VP |
| --- | ---: | ---: | --- | ---: |
| Previous AI | 291 | 58.2% | 53.8–62.4% | 8.730 |
| Fallback resource planning | 298 | 59.6% | 55.2–63.8% | 8.682 |

The observed change is **+1.4 percentage points**, with an approximate paired
95% interval of **-1.9 to +4.7 points**, calculated from the sample standard
error of per-seed win-indicator differences. The new policy alone won 39 paired
seeds and the old policy alone won 32. **No reliable win-rate improvement is
established**; these results also do not prove equivalence or rule out regression.
The larger screen gain did not carry through to a clear validation gain.

| Behavior over 500 games | Previous | New |
| --- | ---: | ---: |
| Bank/port trades | 2,395 | 2,790 |
| Settlements built (including setup) | 1,968 | 2,012 |
| Cities built | 958 | 981 |
| Roads built | 3,318 | 3,474 |
| Cards discarded | 6,412 | 5,335 |
| Development cards bought | 2,594 | 2,329 |
| Held Largest Army at finish | 276 | 254 |
| Held Longest Road at finish | 189 | 197 |

These counts show changed behavior, not isolated causal effects: games diverge
after policy differences. In particular, more expansion and fewer discarded
cards do not by themselves prove a stronger player. The new policy remains
enabled to fix the no-goal dead end and inconsistent purchase cap; the frozen
baseline is retained for further evaluation.

All **1,000 validation games** completed legally, without exceptions or turn
limits. Both policies had 131, 121, 112, and 136 games in seats 0–3. Mean full-game
runtime was approximately 0.380 seconds versus 0.374 seconds in the four-worker
run; this is not a controlled per-decision timing benchmark.

**115 tests pass**, including an engine-driven bank-trade → roads → settlement
sequence, resource reservations, blocked/unavailable routes, piece limits,
development stockpile and deck limits, preservation of existing building goals,
and analyzer neutrality/request-versus-outcome checks. The ordinary evaluator
also completed a three-game-per-policy smoke check. These results apply to the
tested opponent matchup; no broad opponent-population claim is made.

## Reproduce

From `catan-ai`:

```sh
.venv/bin/python -m unittest discover -s tests
PYTHONHASHSEED=0 .venv/bin/python -m benchmarks.no_goal \
  --games 500 --seed 15000 --output results/no-goal-validation.json
.venv/bin/python play_analysis.py --seed 42 \
  --output results/game-analysis-updated.txt --json results/game-analysis-updated.json
```

Raw results are local generated files under ignored `results/`; source, the
frozen baseline, tests, and this report are intended for version control.
