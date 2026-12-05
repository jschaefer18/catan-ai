# Historical experiment notes

This file preserves the project's earlier milestone-by-milestone experiment log. Its commands, filenames, player behavior, and results describe the repository at those earlier stages; some commands and numbers are obsolete. For the current project scope and how to run the software, use the [README](../README.md) and [project overview](PROJECT_OVERVIEW.md). For current broad comparisons, use the [model improvement report](MODEL_IMPROVEMENT_REPORT.md), [tournament matrix](TOURNAMENT_MATRIX_REPORT.md), and [adaptive router report](ADAPTIVE_ROUTER_REPORT.md). Focused reports in `docs/` provide the authoritative details for their specific experiments.

# Catan AI

BYU-Idaho CS 499 senior project using the local editable Catanatron engine and Python 3.11.

The first heuristic selects settlements by expected production and complementary resources, and cities by extra production. Other action priorities retain the original player, preserved in `baseline_player.py`. See [STATE_API.md](STATE_API.md) for inspected engine APIs and scoring details. No engine source changes were made for this milestone.

## Run

```sh
.venv/bin/python run_game.py
.venv/bin/python -m unittest test_heuristic
.venv/bin/python evaluate.py --games 100 --seed 0
```

Evaluation runs each player against three RandomPlayers and saves individual seeds, winners, points, turns and errors to `evaluation_results.json`. Seating is shuffled by the engine. Equal seeds provide reproducible starting conditions, but strategies consume random draws differently as games progress.

## Initial evaluation

100 games per player, seeds 0–99, target 10 points:

| Player | Wins | Average final VP | Errors | Games at turn limit |
| --- | --- | --- | --- | --- |
| Original baseline | 22 (22%) | 5.84 | 0 | 1 |
| First heuristic | 59 (59%) | 7.99 | 0 | 0 |

Both runs returned for all 100 games; the baseline's turn-limit game had no winner. Win rate uses all requested games as denominator. Two tests pass, including legality checks throughout a seeded game. This is an initial sample against weak opponents, not proof of performance against stronger players.

Next: inspect road/expansion choices, improve trading and robber decisions, then evaluate on more seeds and stronger opponents. The player still chooses the first road and falls back to the first legal action for other decisions. Ports and strategic resource weights are not scored yet; search and reinforcement learning remain later milestones.

## Robber milestone

Robber decisions now score blocked output, prioritize runaway/near-winning opponents, favor shared opponent tiles in close games, penalize our own blocked output, and reward denial of productive rival ore/brick when our production share is at least two-thirds. Only visible opponent points are used. Exact scoring assumptions are documented in `STATE_API.md`.

Comparison against three RandomPlayers, 500 games per version, fresh seeds 100–599:

| Player | Wins | Average final VP | Errors | Turn-limit games |
| --- | --- | --- | --- | --- |
| Previous settlement/city heuristic | 342 (68.4%) | 8.646 | 0 | 1 |
| With robber scoring | 382 (76.4%) | 9.026 | 0 | 1 |

Results are saved in `robber_evaluation_results.json`. This comparison uses the same seed set for both versions; it differs from the original 100-game experiment. It supports the combined policy against RandomPlayers, but does not isolate the bonuses or establish optimal weights. Future evaluation should disable one bonus at a time and use stronger opponents plus separate tuning/test seeds.

```sh
.venv/bin/python -m unittest test_heuristic test_robber
.venv/bin/python evaluate.py --comparison pre-robber --games 500 --seed 100 --output robber_evaluation_results.json
```

## Trading milestone

The player now reserves resources for a reachable settlement, or otherwise a city upgrade. It offers surplus cards at 1:1 or 2:1 (maximum two different offers per turn), then uses legal bank/port trades that reduce the goal's shortage without spending reserved ingredients. While waiting on that goal it saves cards rather than buying unrelated roads/dev cards. Accepted outgoing offers are confirmed; incoming offers still default to rejection. The previous policy is saved in `pre_trading_player.py`.

Example: five wood, one brick, one sheep, no wheat can become a settlement through a four-wood-for-wheat trade, retaining the last wood. Exactly one wood/brick/sheep and no wheat provides no surplus to trade, so the player waits.

100 games per version against three default ValueFunctionPlayers, seeds 0–99, in the trading comparison run:

| Policy | Wins | Average final VP | Bank/port trades | Cities built |
| --- | --- | --- | --- | --- |
| Saved previous policy | 6 (6%) | 4.42 | 0 | 64 |
| Goal-based trading and saving | 15 (15%) | 5.45 | 467 | 214 |

Both versions completed with no exceptions or turn-limit games. ValueFunctionPlayers confirmed none of the new player's offers in this run. In a separate 20-game check against RandomPlayers, the new player won 19 games versus 13 for the previous version, and confirmed 151 player trades. The small random-opponent check is primarily a lifecycle smoke test.

The stronger-opponent results support the combined trading/saving change, not each part independently or an optimal goal policy. The saved player's rerun differs from the earlier 4/100 check; seeded runs can vary across Python processes because the engine constructs some action lists from sets and breaks ties by iteration order. Treat benchmarks as samples and use larger/independent runs before tuning. Both versions use the same starting seeds in this comparison.

18 tests pass, including full-game engine legality validation and focused trading cases. Details are in `STATE_API.md`; raw game results and action counts are saved in `trading_evaluation_results.json` and `trading_random_results.json`.

```sh
.venv/bin/python -m unittest test_heuristic test_robber test_trading
.venv/bin/python evaluate_trading.py --games 100
```

## Board-aware opening milestone

`opening.py` rates resource scarcity from whole-board dice probabilities, scores marginal production and resource coverage across both starting settlements, and gives small bonuses for useful matching ports. The first pick considers a discounted complementary second pick; initial roads favor productive expansion targets, including ports. Later game logic is unchanged. The old player is preserved in `pre_opening_player.py`.

Against three ValueFunctionPlayers on seeds 100–199 (100 games each), both openings won 10 games. Average VP was 5.34 → 5.81; starting resource types 4.01 → 4.36; wheat-and-ore starts 60% → 87%. Raw starting production fell from 0.594 to 0.563 expected cards/roll. This is improved coverage, not demonstrated win-rate improvement or an optimal opening. Full results and an example board's resource ratings are in [OPENING_REPORT.md](OPENING_REPORT.md). There were no exceptions/turn-limit games, and all 26 tests pass.

```sh
.venv/bin/python -m unittest test_heuristic test_robber test_trading test_opening
.venv/bin/python evaluate_opening.py --games 100 --seed 100
```

## Selected opening weights

Tuning is stopped. The default opening now uses a 3-pip diversity bonus and repeat penalty 1. Across the completed 500-game validation, this setting tied the prior opening at 12% wins and scored 6.146 average VP versus 6.090. It was selected by win rate, then average VP; no win-rate improvement is claimed. 13 weight settings plus the simple opening were screened, with 2,900 completed experiment games in total. The final additional validation runs were intentionally canceled and excluded. See [OPENING_TUNING_REPORT.md](OPENING_TUNING_REPORT.md) for full results and reproducible commands.

## Road expansion milestone

The AI now directs roads toward productive legal settlement sites within three new roads, avoids enemy-blocked routes, and skips optional dead ends. It can spend surplus wood/brick on useful expansion while saving ore/wheat for a city; previously that city-saving goal could prevent all expansion. Reachable settlement goals still reserve their ingredients. Setup behavior and selected opening weights are unchanged.

100 games each against three ValueFunctionPlayers, seeds 0–99 and Python hash seed 0:

| Policy | Wins | Average VP | Road builds | Settlement builds |
| --- | --- | --- | --- | --- |
| Saved previous policy | 15 (15%) | 6.18 | 544 | 264 |
| Directed expansion | 24 (24%) | 7.43 | 553 | 394 |

Build counts include setup and free roads; each version made 200 initial settlement placements. Both runs completed without exceptions or turn-limit games. This is encouraging sample evidence, not a universally established 24% win rate. The old policy is preserved in `pre_roads_player.py`, and individual results are in `road_evaluation_results.json`. All 34 tests pass. Longest Road strategy and port-aware later expansion remain future work.

```sh
.venv/bin/python -m unittest test_heuristic test_robber test_trading test_opening test_expansion
PYTHONHASHSEED=0 .venv/bin/python evaluate_roads.py --games 100 --seed 0
```
