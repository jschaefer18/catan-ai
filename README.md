# Catan AI

An explainable, rule-based AI player for *Settlers of Catan*, with tools to inspect decisions, compare strategy versions, and play in a browser.

## What the project is

Catanatron is the game engine. It owns the Catan rules, legal actions, and authoritative game state. This project adds a Python player that uses readable heuristics to choose among the engine's legal actions. Its strategy considers board production and dice odds, resource needs, building sites, roads, ports, development cards, the robber, trade, and victory-point awards.

The project also includes:

- A command-line game runner and decision analyzer that records what each player did and what changed.
- Reproducible simulation and comparison scripts for evaluating the default AI, retained baselines, and specialist strategies.
- A React/Vite browser interface backed by a local Flask server. The browser lets a person play, choose two to four AI models to watch, adjust spectator speed, inspect trade offers, and review final scores including revealed victory-point cards. The server uses Catanatron's game state and rules.

The default player is a hand-built heuristic, not a trained machine-learning model. The optional **Adaptive Catan AI** switches between existing strategy profiles using public game conditions; it remains experimental because fresh-seed evaluation has not shown a reliable improvement over the balanced player. The latest candidate screen likewise did not establish a general win-rate or point gain. The project's claim is that strategies can be explained and evaluated, not that a particular win rate is guaranteed.

For the project's purpose, completed features, and evaluation limits, see the [project overview](docs/PROJECT_OVERVIEW.md). The current requirement-by-requirement status and evidence gaps are in the [requirements verification snapshot](docs/REQUIREMENTS_VERIFICATION.md); the full requirements are in the [requirements specification](docs/requirements/CatanAI_Requirements_Specification.docx).

## Run the browser game locally

The repository expects the editable Catanatron checkout in a sibling directory named `catanatron` (for example, `SeniorProject/catan-ai` beside `SeniorProject/catanatron`). From this repository, install its web dependencies into the existing virtual environment:

```sh
.venv/bin/python -m pip install -e '../catanatron/.[web]'
```

Start the game API in one terminal:

```sh
.venv/bin/python web_server.py
```

Start the React app in another terminal:

```sh
cd web
npm ci
npm run dev -- --host 127.0.0.1
```

Open <http://localhost:5173>. Keep both processes running while you play. Vite serves the UI and proxies `/api` requests to Flask on port 5001. Local browser games are stored in the ignored `results/web_games.sqlite` database.

## Run a simulation or inspect decisions

Commands below run from the repository root and use its `.venv` environment:

```sh
.venv/bin/python run_game.py
.venv/bin/python play_analysis.py --seed 42 --show-options
PYTHONHASHSEED=0 .venv/bin/python -m benchmarks.evaluate --games 100
.venv/bin/python -m unittest discover -s tests
```

The analyzer also supports `--step` to pause between decisions, `--player adaptive` to inspect the adaptive player, `--opponent` to select other seats, and `--json results/game-analysis.json` to save structured data. It includes private hands and actual victory points, so use it as a local debugging and spectator tool, not as a player's public-information view.

Benchmark scripts write generated JSON under the ignored `results/` directory. Use fixed seeds and the same opponents when comparing versions. Read each report's matchup, sample size, and uncertainty before drawing conclusions; a result against one opponent roster is not a universal Catan win rate.

## Code map

| Path | Purpose |
| --- | --- |
| `catan_ai_player.py` | Main heuristic player and selectable specialist profiles |
| `adaptive_player.py` | Experimental public-state strategy router |
| `opening.py`, `building_goals.py`, `expansion.py`, `longest_road.py` | Placement, target selection, expansion, and road-race logic |
| `trading.py`, `discarding.py`, `fallback_planning.py`, `endgame.py`, `ports.py`, `development.py` | Trade decisions, forced discards, resource plans, ports, cards, and endgame finishes |
| `web/`, `web_server.py` | React/Vite client and Flask integration with Catanatron |
| `play_analysis.py`, `benchmarks/` | Decision traces, simulation, and strategy comparisons |
| `tests/` | Unit tests and game-legality checks |
| `docs/` | Project overview, engine notes, requirements, and experiment reports |
| `results/` | Local generated results and browser-game database; ignored by Git |

## Documentation guide

- [Project overview](docs/PROJECT_OVERVIEW.md): project purpose, architecture, implemented scope, and known limits.
- [Experiment index](docs/EXPERIMENT_HISTORY.md): chronology and links to strategy evaluations.
- [Latest model comparison](docs/MODEL_IMPROVEMENT_REPORT.md) and [tournament matrix](docs/TOURNAMENT_MATRIX_REPORT.md): current broad comparisons.
- [Adaptive router evaluation](docs/ADAPTIVE_ROUTER_REPORT.md): design and fresh-seed validation.
- [Requirements verification](docs/REQUIREMENTS_VERIFICATION.md): current implementation evidence and remaining demonstration gaps.
- [Decision and engine notes](docs/STATE_API.md): Catanatron state, legal-action, and analyzer details.
- [Requirements specification](docs/requirements/CatanAI_Requirements_Specification.docx): project requirements and demonstration criteria.

The remaining experiment reports in `docs/` document focused features such as opening placement, building goals, trading, discarding, roads, ports, and endgame planning. Their results are historical and should be read with the newer comparisons in mind.
