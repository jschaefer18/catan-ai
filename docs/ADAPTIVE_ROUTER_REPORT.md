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
2. Use Road Baron when a Longest Road capture or one-road defense is feasible.
3. Use City and Army after three settlements when a five-pip city is within
   four missing cards.
4. Use Frontier Builder before three settlements when a five-pip settlement
   is reachable directly or within three roads.
5. Use Harbor Trader when its matching 2:1 port is nearby and its resource has
   at least six production pips, above the player's average resource output.
6. Use Balanced when no specialist condition applies.

The analyzer records each selected mode and its reason. The web app offers
**Adaptive Catan AI** as a selectable opponent.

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
```

Raw paired game records are saved under ignored `results/`.
