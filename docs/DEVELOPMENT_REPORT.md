# Development-card experiments

The pre-development player is retained in `benchmarks/players/before_development.py`.
It shares the unchanged opening and road-expansion modules with the current player.
The engine was not modified.

## Policies

All new variants use the same deliberate card-playing rules:

- Play a Knight before rolling when it removes a robber from our production or
  immediately takes Largest Army. Otherwise play after rolling to pursue an army
  we do not already hold; keep defensive Knights when already holding the award.
- Roll before playing resource-gaining cards. Use Year of Plenty to reduce the
  selected building's shortage, preferring a combination that completes its cost.
- Use Monopoly when opponents collectively hold at least four of that resource,
  or at least two that complete our building goal. Infer the aggregate as
  `19 - bank - own hand`; never inspect individual opponents' resource hands.
  This assumes the standard 19-card resource bank is public information.
- Play Road Building when the existing expansion scorer finds a useful route.
  The existing road selector chooses each resulting free road.
- Let the engine's legal-action list enforce card ownership, purchase-turn
  restrictions, bank availability, and the one-development-card-per-turn limit.

Purchasing variants:

| Variant | Buying rule after available settlement/city builds |
| --- | --- |
| Baseline | Frozen previous behavior, including original card timing |
| Play-only | New playing rules, original buying behavior |
| Surplus | Buy if the cost preserves resources reserved for the building goal |
| Balanced | Also buy if the building goal is at least three cards short |
| Eager | Buy whenever affordable before trading/saving for a building |
| Balanced-m2 | Balanced, with Monopoly's minimum haul reduced from four to two |

The new purchase path stops buying when two playable-type cards remain in hand;
Victory Point cards do not count toward that cap. Existing behavior when no
building goal exists is retained. Ready settlements and cities retain priority
over purchases. These experiments do not change opening, trading, discarding,
settlement valuation, or Longest Road strategy.

## Evaluation design

`benchmarks.development` records per-game wins, actual VP, seat, Largest Army,
action counts, elapsed time, and turn-limit outcomes. Every chosen action is
checked for legality, and exceptions stop the run. The engine shuffles seating;
matching seeds give each policy matching initial seats and maps. Different
strategies consume random draws differently, so matching seeds do not guarantee
identical later dice rolls.

Screening used seeds 1000–1099, with 100 games per policy. A first exploratory
native-order screen favored Eager (46 wins), then Balanced (41), over Baseline
(32). A separate canonical-order screen produced the table below. Its 24-game
repeat using a different worker count matched all non-timing record fields.

| Canonical-order screening policy | Wins / 100 | Average VP |
| --- | ---: | ---: |
| Baseline | 62 | 9.03 |
| Play-only | 63 | 9.14 |
| Surplus | 64 | 9.16 |
| Balanced | 66 | 9.21 |
| Eager | 81 | 9.57 |
| Balanced-m2 | 66 | 9.21 |

Canonical ordering sorts actions by type and value for every player. This changes
opponent tie-breaking and substantially changes the measured baseline, so it is
**a sensitivity experiment, not the headline performance benchmark**.
`PYTHONHASHSEED=0` alone does not fully stabilize native action order across
processes; tuples containing `None` can still have process-dependent hashes.
Native-order results should be treated as sampled performance, not an exact
cross-process replay guarantee.

The final validation uses 500 fresh seeds (2000–2499) per policy against three
ValueFunctionPlayers, with the engine's normal action order. Eager, Balanced,
and the frozen baseline were selected before viewing these validation results.
No policy thresholds are tuned on the validation set.

## Fresh-seed validation results

| Policy | Wins / 500 | Win rate | 95% Wilson interval | Average VP | Held Largest Army at finish |
| --- | ---: | ---: | --- | ---: | ---: |
| Frozen baseline | 154 | 30.8% | 26.9–35.0% | 7.556 | 50 |
| Balanced | 181 | 36.2% | 32.1–40.5% | 7.730 | 87 |
| Eager (selected default) | 234 | **46.8%** | 42.5–51.2% | **8.318** | **283** |

Eager improved the observed win rate by **16.0 percentage points** (about 52%
relative). Pairing win indicators by seed gives an approximate 95% interval of
**11.1–20.9 percentage points** for this difference: Eager alone won 125 paired
seeds, and Baseline alone won 45. This normal interval uses the sample standard
error of the 500 paired differences. The same calculation for Balanced gives
+5.4 points, with a 1.1–9.7-point interval. These intervals measure game-sample
uncertainty, not generalization to different opponents or engine configurations.

All 1,500 validation games completed without exceptions, illegal decisions, or
turn limits. Seats 0–3 occurred 126, 118, 123, and 133 times respectively for each
policy. Eager bought 2,759 cards versus Baseline's 832, and played 1,300 Knights
versus 350. Eager built fewer cities (1,038 versus 1,501), illustrating the
tradeoff: spending earlier on cards improved the overall result in this matchup.
The army figures support an army-focused explanation, but the experiment does
not isolate the causal contribution of each card type.

`CatanAIPlayer` now defaults to Eager with a four-card Monopoly threshold.
The tests cover all four card types, resource selection, pre-roll timing, public
information use, purchase reservations, stockpile limits, and building priority.
All **56 tests pass**. The final default also passed the ordinary evaluator's
smoke check against the retained pre-development baseline.

The previous README's 24% result used a different 100-seed sample; it is not the
control for this change. Use the simultaneous 30.8% baseline above. The policy
has been validated against three ValueFunctionPlayers, not human players or a
broad opponent population. Native action-order variability remains a limitation
of exact replay; the canonical sensitivity screen independently favored Eager.

## Reproduce

From `catan-ai`:

```sh
.venv/bin/python -m unittest discover -s tests
PYTHONHASHSEED=0 .venv/bin/python -m benchmarks.development \
  --games 100 --seed 1000 --action-order canonical \
  --output results/development-screen.json
PYTHONHASHSEED=0 .venv/bin/python -m benchmarks.development \
  --games 500 --seed 2000 --policies baseline eager balanced \
  --output results/development-validation.json
```

Raw JSON is generated under ignored `results/`; policy definitions, the frozen
baseline, tests, and this report are tracked. The ordinary evaluator also accepts
`--baseline before-development`.
