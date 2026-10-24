# Goal-aware discarding

The previous player is retained in `benchmarks/players/before_discard.py`.
The only decision-path change is a discard handler at the start of `decide()`.
The historical building-goal experiment now imports that snapshot so that its
policies do not silently acquire the new discard behavior. The engine is unchanged.

## Policy

Previously, forced discards fell through to the first legal action, normally
the first resource held in the engine's resource ordering. The new policy:

1. Recomputes the current building goal from the remaining hand and available
   settlement/city targets, including during opponents' turns.
2. Discards a card above the goal's resource reservation whenever possible.
3. Prefers the largest surplus, then higher own production, then larger holdings.
4. If no surplus remains, prefers a reserved resource with higher own production,
   then larger holdings. Final ties use fixed resource order.
5. With no building goal, uses the same rule with zero reservations.

The engine requests one card per decision and enforces the total discard count.
The policy only returns supplied legal discard actions. It reads our hand and
public board information, counts cities' production twice, and does not inspect
opponents' private hands. Income is nominal dice-weighted production; it does
not model robber duration or time to replace a card. It does not explicitly
reserve development-card costs or optimize port-trade bundles.

For example, a funded settlement hand of one wood, brick, sheep, and wheat plus
four ore retains the complete settlement cost after four discards. A funded city
hand with three spare wood discards those wood before touching ore or wheat.

## Evaluation

A 20-game-per-policy smoke check used seeds 7000–7019. No policy tuning followed
it. Validation used **500 fresh seeds, 8000–8499, per policy**, against three
ValueFunctionPlayers, normal engine action ordering, Python hash seed 0, and four
workers. Every player's decision is checked for legality; exceptions fail the run.

| Policy | Wins / 500 | Win rate | 95% Wilson interval | Average VP |
| --- | ---: | ---: | --- | ---: |
| Previous player | 243 | 48.6% | 44.2–53.0% | 8.306 |
| Goal-aware discarding | 280 | **56.0%** | 51.6–60.3% | **8.632** |

Observed improvement: **7.4 percentage points**. The approximate paired 95%
interval is **3.0–11.8 points**, using the standard error of per-seed win-indicator
differences. The new policy alone won 83 paired seeds; the previous policy alone
won 46. This supports improvement in this matchup, not a universal 56% win rate.

All **1,000 validation games** completed without exceptions, illegal decisions,
or turn-limit outcomes. Both policies had the same initial seat distribution:
127, 124, 127, and 122 games in seats 0–3. The new player built 2,058 settlements
(including setup) and 1,106 cities versus 1,940 and 1,068. Both held Largest Army
in 284 games. The new policy discarded 6,790 cards versus 7,234; these totals
reflect diverging game trajectories, not fewer discards from the same hand.

Matching seeds give matching boards and initial seats, but strategy changes
alter subsequent random draws. Native action ordering can also vary across
processes despite the fixed Python hash seed. The intervals quantify sampled
game uncertainty, not variation across opponent populations or engine versions.
Compare these simultaneous results, not percentages from older seed samples.

The policy is enabled by default. **85 tests pass**, including full-game legality,
an engine-driven out-of-turn discard sequence, funded-goal preservation, forced
reservation loss, no-goal behavior, legal-candidate filtering, stable ties, and
city production. The ordinary evaluator also smoke-tested the new default.

## Reproduce

From `catan-ai`:

```sh
.venv/bin/python -m unittest discover -s tests
PYTHONHASHSEED=0 .venv/bin/python -m benchmarks.discarding \
  --games 500 --seed 8000 --output results/discarding-validation.json
PYTHONHASHSEED=0 .venv/bin/python -m benchmarks.evaluate \
  --baseline before-discard --games 100
```

Raw per-game records are local under ignored `results/`. Source, tests, the
baseline snapshot, and this report are intended for version control.
