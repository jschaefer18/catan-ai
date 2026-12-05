# City and Army specialist

City and Army is a separate heuristic archetype built on the balanced player.
It targets a productive city and development-card economy while keeping enough
early settlement expansion to avoid the overinvestment seen in the first
versions. It uses the shared eager development-card purchasing, Knight timing,
trading, robber, discarding, and endgame policies.

## Current policy

- Setup uses the same ore and wheat weights as the balanced opening and a
  slightly higher sheep weight (0.95 versus the opening scorer's 0.9).
- Before owning three settlements, it gives no special priority to cities.
- After three settlements, it gives a 1.2 multiplier to a city goal only when
  the target site produces at least five dice pips. It can also pursue such a
  city when no new settlement site remains.
- Otherwise, city and settlement goals use the same production-versus-shortage
  ranking as the shared dynamic goal policy.

The gate is intended to retain settlement access early and invest in cities
once the player has established its network. The pip cutoff avoids spending the
city premium on a low-output site.

## Screening

The first screen found that stronger opening and city-goal biases increased
city construction but reduced wins and settlements. The strongest screen
setting (ORE 2.6, WHEAT 2.2, SHEEP 1.6, city multiplier 1.8) won 47/100, while
the balanced player won 68/100 on those seeds. Those settings were rejected.

The city-goal gate was then added and four restrained settings were compared
on seeds 21000–21099 against three ValueFunctionPlayers:

| Policy | Wins / 100 | Average VP | Largest Army at finish | Cities built |
| --- | ---: | ---: | ---: | ---: |
| Balanced | 68 | 8.87 | 51 | 201 |
| City-neutral | 69 | 8.97 | 49 | 241 |
| City-adaptive | 63 | 8.82 | 54 | 241 |
| City-invest | 59 | 8.79 | 47 | 251 |

City-neutral was selected for fresh-seed validation. It uses a city multiplier
of 1.2 and opening multipliers ORE 1.15, WHEAT 1.2, SHEEP 0.95. The seed screen
is a selection step, not evidence of a win-rate gain.

## Fresh-seed validation

The selected policy was compared with the balanced player on seeds
22000–22299 against three ValueFunctionPlayers. The same seed and seat were
used for both policies. Every selected action was checked for legality.

| Policy | Wins / 300 | Win rate (95% Wilson interval) | Average VP | Largest Army at finish | Cities built |
| --- | ---: | ---: | ---: | ---: | ---: |
| Balanced | 188 (62.7%) | 57.1–67.9% | 8.853 | 150 (50.0%) | 608 |
| City and Army | 202 (67.3%) | 61.8–72.4% | 9.007 | 146 (48.7%) | 703 |

City and Army won 46 paired seeds that the balanced player lost, while the
balanced player won 32 paired seeds that City and Army lost. The paired win
difference is **+4.7 percentage points**, with an approximate 95% interval of
**-1.1 to +10.4 points**. This sample does not establish a general win-rate
improvement. It did build more cities, but held Largest Army slightly less
often at game end; the existing eager development policy already pursues that
award in the balanced player.

All 600 validation games completed without illegal actions or turn limits.
The result supports City and Army as a playable, distinct option in this
matchup, not as a proven upgrade over the balanced player. The evaluation uses
three ValueFunctionPlayers and does not establish performance against human
players or other specialist mixes.

## Reproduce

```sh
PYTHONHASHSEED=0 .venv/bin/python -m benchmarks.city_army \
  --games 100 --seed 21000 --output results/city-army-adaptive-screen.json
PYTHONHASHSEED=0 .venv/bin/python -m benchmarks.city_army \
  --games 300 --seed 22000 --policies balanced city-neutral \
  --output results/city-army-validation.json
```

Raw results live under ignored `results/`. The benchmark records per-game
seeds, seats, outcomes, victory points, largest-army status, action counts, and
checks every chosen action for legality.
