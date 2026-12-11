# Adaptive strategy router

## Implementation

`AdaptiveCatanAIPlayer` is a meta-player that delegates each decision to one of
the existing profiles: Balanced, City and Army, Harbor Trader, Road Baron, or
Frontier Builder. Each profile is initialized at game start and receives every
game action through its `step` hook, so its trade state stays current while it
is inactive. The router switches profiles only at the start of a normal turn.
The opening remains Balanced. Discard, robber, trade, and endgame behavior comes
from the selected expert, and every returned action remains an engine legal
action.

The router uses public state and applies this priority:

1. Use Balanced within two points of victory.
2. Use Road Baron when a legal road plan can bring the player within two roads
   of capturing Longest Road or defending the current award.
3. Use City and Army when a city is within four missing cards, or when the
   player can make progress in the Largest Army race with a knight in hand or
   a knight card they can buy.
4. Use Frontier Builder before three settlements when a five-pip settlement
   is reachable directly or within three roads.
5. Use Harbor Trader when its matching 2:1 port is nearby and its resource has
   at least six production pips, above the player's average resource output.
6. Use Balanced when no specialist condition applies.

The analyzer records each selected mode and its reason. The web app offers
**Adaptive Catan AI** as a selectable opponent. A route unit test covers
Longest Road pressure, Largest Army progress, and unrelated states. The
Largest Army trigger makes the opportunity visible to the router; it does not
guarantee that a development-card purchase or award will be strategically
profitable.

## Follow-up route check

After broadening the road and army triggers, a fresh 960-game paired comparison
used seeds 32000–32039 with the same seat-order blocking method described
below. Balanced won 337 games (35.10%) and Adaptive won 331 (34.48%). The
paired win-rate change was -0.63 percentage points (95% block interval
-2.84 to +1.59); average VP changed by -0.018 (95% block interval -0.116 to
+0.081). No games hit the turn limit. The router selected Road Baron more
often than in its initial screen (2,217 turns) and selected City and Army
3,536 times. This confirms the added routes are exercised, while the outcome
comparison still does not establish an Adaptive advantage.

A separate 200-game two-player route comparison produced 104 wins for each
version and nearly identical average VP (8.09 old route, 8.08 updated route).
The updated router selected Road Baron 757 times versus 136 for the previous
route. Treat this as a route-behavior check, not evidence of a performance
gain.

## Paired evaluation

Each comparison replaced Balanced with Adaptive in the same four-player
lineup, seed, and player input order. Every lineup containing Balanced was
played in all 24 input orders, with two board seeds per lineup: **960 paired
games** for the screen and another **960** on fresh validation seeds. Each
version had 240 games in each actual seat. All chosen actions were checked for
legality; no games hit the turn limit.

The 24 seat orders within a lineup share one board seed. The approximate 95%
intervals therefore use block means from 40 independent lineup-and-board
blocks, rather than treating all 960 games as independent.

| Run | Seeds | Balanced wins | Adaptive wins | Paired win-rate change (95% block interval) | Paired VP change (95% block interval) |
| --- | --- | ---: | ---: | ---: | ---: |
| Screen | 30000–30039 | 360 / 960 | 377 / 960 | +1.8 pp (-0.1 to +3.6) | +0.045 (-0.021 to +0.110) |
| Fresh validation | 31000–31039 | 357 / 960 | 354 / 960 | -0.3 pp (-2.0 to +1.4) | -0.002 (-0.067 to +0.063) |

The screen looked promising, but the fresh validation did not reproduce a
gain. **Keep Balanced as the default.** Adaptive remains available as an
experimental opponent; the current data does not establish it as stronger.

On the screen, the router selected Balanced for 8,277 turns, Frontier Builder
for 2,984, City and Army for 3,390, Road Baron for 544, and Harbor Trader for
654. It switched profiles an average of 3.84 times per game. On validation,
all five profiles were also selected, with 4.01 switches per game. The screen
and validation results show that the router is using multiple experts; they
do not establish that the selection rules improve outcomes.

## Reproduce

From `catan-ai`:

```sh
PYTHONHASHSEED=0 .venv/bin/python -m benchmarks.adaptive_comparison \
  --repeats 2 --seed 30000 --output results/adaptive-comparison.json
PYTHONHASHSEED=0 .venv/bin/python -m benchmarks.adaptive_comparison \
  --repeats 2 --seed 31000 --output results/adaptive-comparison-validation.json
PYTHONHASHSEED=0 .venv/bin/python -m benchmarks.adaptive_comparison \
  --repeats 2 --seed 32000 --output results/adaptive-comparison-followup.json
```

Raw paired game records are saved under ignored `results/`.
