# Full-roster tournament matrix

## Design

Seven players were compared: Balanced Catan AI, City and Army, Harbor Trader,
Road Baron, Frontier Builder, Catanatron's ValueFunctionPlayer, and
RandomPlayer. Every possible four-player lineup was played in all 24 seat
orders, on two board seeds per lineup: **1,680 games total**. Each player took
part in 960 games and occupied every seat 240 times. All actions were checked
against the engine's legal-action list. No game hit the turn limit.

The table reports each player's win rate across all lineups and its 95% Wilson
interval. These intervals are descriptive: games share lineups and seeds, so
they are not a paired test of one model against another.

| Player | Wins / 960 | Win rate (95% interval) | Average VP | Largest Army | Longest Road | Mean road length |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Balanced Catan AI | 360 | 37.5% (34.5–40.6%) | 7.69 | 301 | 274 | 4.88 |
| City and Army | 359 | 37.4% (34.4–40.5%) | **7.75** | 268 | 233 | 4.65 |
| Harbor Trader | 333 | 34.7% (31.7–37.8%) | 7.56 | 275 | 224 | 4.68 |
| Road Baron | 327 | 34.1% (31.1–37.1%) | 7.29 | 219 | **404** | **5.90** |
| Frontier Builder | 264 | 27.5% (24.8–30.4%) | 7.14 | 156 | 377 | 5.56 |
| ValueFunctionPlayer | 37 | 3.9% (2.8–5.3%) | 5.06 | 4 | 143 | 4.56 |
| RandomPlayer | 0 | 0.0% (0.0–0.4%) | 2.29 | 10 | 6 | 2.55 |

## Findings

- **Balanced and City and Army are effectively tied in this sample.** Their win
  rates differ by 0.1 percentage point and their intervals overlap widely.
  City and Army has the highest average VP, while the balanced player wins one
  more game and holds Largest Army more often. In the 480 games containing
  both, Balanced won 160 and City and Army won 145; another player won the
  other 175.
- **Road Baron delivers its intended road focus but gives up score elsewhere.**
  It holds Longest Road in 404 games and averages 5.90 roads, both the highest
  results, while averaging 0.40 fewer VP than Balanced and winning 3.4 points
  less often. It also builds fewer cities and buys fewer development cards
  than Balanced in this run.
- **Frontier Builder is the clearest improvement target.** It averages 5.56
  roads and builds settlements at a similar rate to Balanced (3,859 versus
  3,760), but has fewer city builds (1,338 versus 1,772), development-card
  purchases (2,965 versus 4,013), and Largest Army finishes (156 versus 301).
  Its current expansion-first weighting appears to convert into points less
  reliably.
- **Harbor Trader reaches more resource-specific 2:1 ports** (0.52 per game,
  versus 0.39 for Balanced), but its win rate and average VP are lower. Port
  access is being achieved; the next question is whether the value assigned to
  a port accounts for time-to-reach and the amount of surplus available to
  trade.
- **Seat balance is exact.** All seven players had 240 games in each actual
  seat. Seat 0 had the highest win rate for Balanced, City and Army, Harbor
  Trader, and Road Baron. The total results average over that positional
  variation; a future comparison can include seat as a model factor.
- **Reference opponents separate skill levels but do not explain specialist
  rankings.** Every RandomPlayer game was won by another player. ValueFunction
  won 37 games, or 3.9%, in this mixed table. These opponents confirm the
  heuristic players can handle weak play; their rates should not be compared
  directly with earlier tests where three ValueFunctionPlayers were the entire
  opponent field.

## Improvement candidates

1. **Rebalance Frontier Builder's expansion payoff.** Keep settlement access
   as a goal, then increase city/development-card priorities once its network
   has enough settlement sites or a useful resource engine. Evaluate win rate,
   points, Largest Army, and the number of settlements that remain un-upgraded.
2. **Make Longest Road pursuit more conditional.** Road Baron demonstrates that
   road awards can be acquired, but not that its current opening and race
   commitment is worth the lost city/development pace. Compare a version that
   starts or continues the race only when its expected road length, lead gap,
   and available wood/brick make the award attainable at reasonable cost.
3. **Gate port pursuit on expected trading volume.** Keep the Harbor Trader's
   useful-port preference when production can generate a surplus, and reduce
   the bonus when the target is distant or its resource is needed for builds.
4. **Inspect the City and Army knight policy.** Despite its profile, City and
   Army held Largest Army in fewer games than Balanced (268 versus 301). Its
   game records show 1,875 Knight plays, compared with 2,105 for Balanced.
   Review whether its development-card decisions preserve and time Knights
   well enough to contest the award.

The strongest next experiment is a focused Frontier Builder screen, followed
by a held-out seat-balanced evaluation against Balanced and City and Army. The
current full matrix is a broad matchup sample; the two board seeds per lineup
are not enough to tune detailed weights directly.

## Reproduce

From `catan-ai`:

```sh
PYTHONHASHSEED=0 .venv/bin/python -m benchmarks.tournament_matrix \
  --repeats 2 --seed 30000 --workers 4 \
  --output results/tournament-matrix.json
```

The raw game-by-game data is saved under ignored `results/`.
