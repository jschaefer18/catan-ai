# Catan AI

BYU-Idaho CS 499 senior project: an explainable heuristic player for Settlers of Catan using the local editable Catanatron engine and Python 3.11.

The player scores starting settlements using whole-board resource scarcity, dice probabilities, resource coverage and ports. It targets robber moves strategically, trades surplus cards toward building goals, preserves required resources, and directs roads toward productive settlement sites. Catanatron handles game rules and legal actions; its source was not modified for these changes.

## Layout

```text
catan_ai_player.py       Player decisions and goal-based trading
opening.py               Opening placement and initial-road scoring
expansion.py             Settlement-directed road expansion
run_game.py             Run one game
benchmarks/             One evaluation command and two retained comparison players
  players/              Original baseline and frozen pre-road policy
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

The benchmark compares the current player with the frozen pre-road player, each against three ValueFunctionPlayers. For the original fixed-priority baseline or random opponents:

```sh
PYTHONHASHSEED=0 .venv/bin/python -m benchmarks.evaluate --baseline original --opponent random --games 100
```

Raw results default to `results/evaluation.json`. Fixing Python's hash seed stabilizes action-order tie breaks; strategies still consume random draws differently. Exceptions fail the run rather than silently counting as losses.

## Latest results

100 games per version against three ValueFunctionPlayers, seeds 0–99, Python hash seed 0:

| Policy | Wins | Average VP | Road builds | Settlement builds |
| --- | --- | --- | --- | --- |
| Before directed road expansion | 15 (15%) | 6.18 | 544 | 264 |
| Current AI | 24 (24%) | 7.43 | 553 | 394 |

Build counts include setup/free roads; each policy made 200 initial settlement placements. Neither run had exceptions or turn-limit games. All 34 tests pass. These are sample results, not a guaranteed win rate.

Opening tuning selected a 3-pip diversity bonus with repeat penalty 1. It tied the previous opening's 12% win rate in the completed 500-game validation, with slightly higher average points; no opening win-rate improvement is claimed.

## Documentation

- [Engine APIs and heuristic rules](docs/STATE_API.md)
- [Opening comparison](docs/OPENING_REPORT.md)
- [Opening tuning results](docs/OPENING_TUNING_REPORT.md)
- [Historical experiment notes](docs/EXPERIMENT_HISTORY.md)

## What belongs in Git

Commit source, tests, the retained benchmark players, and Markdown findings. Generated result JSON belongs in the ignored `results/` directory. Older experiments are preserved locally in the ignored archive; they are not required to run or evaluate the current player. Ignore rules target these directories, leaving future JSON configuration files trackable.

Remaining work includes Longest Road strategy, port-aware later expansion, stronger development-card decisions and incoming trade evaluation.
