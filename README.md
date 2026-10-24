# Catan AI

BYU-Idaho CS 499 senior project: an explainable heuristic player for Settlers of Catan using the local editable Catanatron engine and Python 3.11.

The player scores starting settlements using whole-board resource scarcity, dice probabilities, resource coverage and ports. It targets robber moves strategically, trades surplus cards toward building goals, preserves required resources, directs roads toward productive settlement sites, deliberately buys and plays development cards, chooses building goals based on its current hand and production, preserves goal resources when discarding, and conditionally pursues Longest Road with continuous-route planning. Catanatron handles game rules and legal actions; its source was not modified for these changes.

## Layout

```text
catan_ai_player.py       Player decisions and goal-based trading
development.py          Development-card timing, selection, and purchases
discarding.py           Goal-aware forced discards
building_goals.py        Dynamic settlement/city goal comparison
opening.py               Opening placement and initial-road scoring
expansion.py             Settlement-directed road expansion
longest_road.py          Conditional road races and two-placement lookahead
fallback_planning.py     Trade/expand when no building is immediately reachable
run_game.py             Run one game
play_analysis.py        Print/save every AI decision, optionally step through
benchmarks/             General evaluator and strategy-specific experiments
  players/              Historical policies, including the pre-fallback-planning baseline
tests/                  Unit tests and full-game legality checks
docs/                   Engine API notes and recorded experiment findings
results/                Generated JSON results (local, ignored)
experiments/archive/    Older scripts and snapshots (local, ignored)
```

## Run

Run commands from this directory using the existing virtual environment:

```sh
.venv/bin/python run_game.py
.venv/bin/python -m unittest discover -s tests
PYTHONHASHSEED=0 .venv/bin/python -m benchmarks.evaluate --games 100
```

### Analyze every player's decisions

```sh
.venv/bin/python play_analysis.py
.venv/bin/python play_analysis.py --seed 42 --step
.venv/bin/python play_analysis.py --seed 42 --show-options --json results/game-analysis.json
```

The analysis runner uses CatanAI as RED and three ValueFunctionPlayers by default.
It prints each decision with the actor, turn owner, action/outcome, hand changes,
development-card changes, points, road lengths, and award changes for every player.
It includes CatanAI's current building goal, explicit reasons when no building goal
exists, and its fallback route/resource target. Each actor's context includes
building locations, nominal production pips, ports, reachable settlement sites,
road pieces remaining, and Knights played. The header lists board tiles and port
access nodes. It does not invent decision reasons or expose opponents' internal scoring. This is a spectator view
including private hands and actual victory points.

The transcript is saved to `results/game-analysis.txt` beside the script, replacing
the previous run. Use `--output results/another-game.txt` to retain separate runs.
`--step` waits for Enter before each decision; enter `q` to save and stop.
`--show-options` also prints engine-listed choices (bots can generate additional
trade offers). `--json` saves structured before/after snapshots and listed choices. In JSON
schema version 2, `action` is the requested decision, `resolved_action` is the
executed engine record, and `result` contains the random outcome. Card draws and
dice rolls are no longer printed as if the AI selected their outcomes.
Use `--opponent random` or `--opponent catan-ai` to change the other three players,
and `--max-decisions 50` for a short trace. The original `run_game.py` is unchanged.

The benchmark compares the current player with the frozen pre-fallback-planning player, each against three ValueFunctionPlayers. For the original fixed-priority baseline or random opponents:

```sh
PYTHONHASHSEED=0 .venv/bin/python -m benchmarks.evaluate --baseline original --opponent random --games 100
```

Raw results default to `results/evaluation.json`. Fixing Python's hash seed reduces action-order variability, but native ordering can still vary across processes; strategies also consume random draws differently. Exceptions fail the run rather than silently counting as losses.

## Latest results

No-building-goal resource planning: 500 fresh games per policy against three
ValueFunctionPlayers, seeds 15000–15499, normal engine action order:

| Policy | Wins | Win rate | Average VP |
| --- | ---: | ---: | ---: |
| Previous AI | 291 | 58.2% | 8.730 |
| Fallback resource planning | 298 | 59.6% | 8.682 |

The observed **+1.4-point** change has an approximate paired 95% interval of
**-1.9 to +4.7 points**: **no reliable win-rate improvement is established**.
The fix enables trading toward road-plus-settlement plans when no building is
immediately reachable, or toward a permitted development-card purchase when
no route is available. It also enforces the purchase cap on the no-goal path.
Bank/port trades increased from 2,395 to 2,790; discarded cards fell from 6,412
to 5,335. These behavior counts do not independently establish playing strength.

All 1,000 validation games completed legally without turn limits; **115 tests pass**.
See the [fallback planning report](docs/NO_GOAL_REPORT.md) for details.

```sh
PYTHONHASHSEED=0 .venv/bin/python -m benchmarks.no_goal \
  --games 500 --seed 15000 --output results/no-goal-validation.json
```

## Earlier Longest Road results

Conditional Longest Road strategy: 500 fresh games per policy against three
ValueFunctionPlayers, seeds 12000–12499, using normal engine action order:

| Policy | Wins | Win rate | Average VP | Held Longest Road at finish |
| --- | ---: | ---: | ---: | ---: |
| Previous AI (with goal-aware discarding) | 242 | 48.4% | 8.428 | 28 |
| Conditional Longest Road | 292 | **58.4%** | **8.626** | **199** |

Observed improvement: **10.0 percentage points** (approximate paired 95% interval:
**6.0–14.0 points**). Average longest route increased from **3.71 to 5.12**.
All 1,000 validation games completed legally without turn limits; at that stage **103 tests passed**.

Paid pursuit requires wood and brick production, a nearby award, and affordable
roads. The AI considers up to two placements, favors continuous extensions and
connections, protects building resources outside funded captures, and stops
unnecessary defense. Free Road Building cards can also target the award.
See the [Longest Road report](docs/LONGEST_ROAD_REPORT.md) for details and limitations.

```sh
PYTHONHASHSEED=0 .venv/bin/python -m benchmarks.longest_road \
  --games 500 --seed 12000 --policies baseline cautious \
  --output results/longest-road-validation.json
```

## Earlier discarding results

Goal-aware discarding: 500 fresh games per policy against three ValueFunctionPlayers,
seeds 8000–8499, using normal engine action order:

| Policy | Wins | Win rate | Average VP |
| --- | ---: | ---: | ---: |
| Previous AI | 243 | 48.6% | 8.306 |
| Goal-aware discarding | 280 | **56.0%** | **8.632** |

The observed gain is **7.4 percentage points** (approximate paired 95% interval:
**3.0–11.8 points**). All 1,000 validation games completed legally without turn
limits, and at that stage all **85 tests passed**. The new policy discards surplus before touching
resources reserved for its building goal. See the [discarding report](docs/DISCARDING_REPORT.md)
for policy details, uncertainty, and reproduction commands.

## Earlier building-goal results

Conservative dynamic building goals: 500 fresh games per policy against three
ValueFunctionPlayers, seeds 6000–6499, using normal engine action order:

| Policy | Wins | Win rate | Average VP |
| --- | ---: | ---: | ---: |
| Previous development-card AI | 231 | 46.2% | 8.308 |
| Conservative dynamic goals | 235 | 47.0% | 8.316 |

The 0.8-point difference is within sampling uncertainty; **no reliable win-rate
improvement is established**. Broader goal formulas and saving for near-term
buildings performed worse and were rejected. The selected policy favors
settlements but switches to a city when its resource-cost advantage is clear,
with production breaking ties. Trades and resource-gaining cards use that same
goal. It avoids extra expansion roads when a settlement site is already open.

At that stage, all **74 tests passed**. The two screening rounds and two validation rounds
completed **3,400 games** with legality checks and no turn limits.
See the [building-goal experiment report](docs/BUILDING_GOALS_REPORT.md).

```sh
PYTHONHASHSEED=0 .venv/bin/python -m benchmarks.goals \
  --games 500 --seed 6000 --policies baseline conservative \
  --output results/goals-final-validation.json
```

## Earlier development-card results

Development-card validation: 500 fresh games per policy against three
ValueFunctionPlayers, seeds 2000–2499, using normal engine action order:

| Policy | Wins | Win rate | Average VP |
| --- | ---: | ---: | ---: |
| Before development-card changes | 154 | 30.8% | 7.556 |
| Moderate card purchasing | 181 | 36.2% | 7.730 |
| Aggressive purchases, deliberate play | **234** | **46.8%** | **8.318** |

The selected policy improved the observed win rate by **16 percentage points**.
All 1,500 validation games completed without exceptions, illegal decisions, or
turn limits. At that stage, all **56 tests passed**. These results apply to this opponent matchup;
they are not a guaranteed win rate. See the [full experiment report](docs/DEVELOPMENT_REPORT.md)
for screening variants, uncertainty, and action-order limitations.

```sh
PYTHONHASHSEED=0 .venv/bin/python -m benchmarks.development \
  --games 500 --seed 2000 --policies baseline eager balanced \
  --output results/development-validation.json
PYTHONHASHSEED=0 .venv/bin/python -m benchmarks.evaluate --baseline before-development --games 100
```

Earlier road-expansion testing recorded 24 wins versus 15 in 100 games per
version, with average VP increasing from 6.18 to 7.43. That older seed sample
is separate from the development-card comparison above.

Opening tuning selected a 3-pip diversity bonus with repeat penalty 1. It tied the previous opening's 12% win rate in the completed 500-game validation, with slightly higher average points; no opening win-rate improvement is claimed.

## Documentation

- [No-building-goal planning and analyzer update](docs/NO_GOAL_REPORT.md)

- [Conditional Longest Road experiments](docs/LONGEST_ROAD_REPORT.md)

- [Goal-aware discarding experiment](docs/DISCARDING_REPORT.md)
- [Existing whole-game move history and visual replay](docs/GAME_REPLAY_NOTES.md)

- [Dynamic building-goal experiments](docs/BUILDING_GOALS_REPORT.md)
- [Development-card experiments](docs/DEVELOPMENT_REPORT.md)
- [Engine APIs and heuristic rules](docs/STATE_API.md)
- [Opening comparison](docs/OPENING_REPORT.md)
- [Opening tuning results](docs/OPENING_TUNING_REPORT.md)
- [Historical experiment notes](docs/EXPERIMENT_HISTORY.md)

## What belongs in Git

Commit source, tests, the retained benchmark players, and Markdown findings. Generated result JSON belongs in the ignored `results/` directory. Older experiments are preserved locally in the ignored archive; they are not required to run or evaluate the current player. Ignore rules target these directories, leaving future JSON configuration files trackable.

Remaining work includes port-aware later expansion, broader multi-step building plans and incoming trade evaluation. Longest Road currently uses bounded two-placement planning rather than a full-game road strategy.
