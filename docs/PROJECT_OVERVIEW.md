# Catan AI project overview

## Purpose

Catan AI is a project about building and evaluating a custom *Settlers of Catan* player. It demonstrates how a hand-built, explainable strategy can make decisions in a complete game, how those decisions can be inspected, and how strategy changes can be compared through repeatable simulation.

The project uses [Catanatron](https://github.com/bcollazo/catanatron) for the rules, legal actions, and game state. The project code supplies the strategy, analysis and evaluation tools, and a browser interface for human play. The browser sends actions to a local Python/Flask server; the server asks Catanatron to validate and apply them. The web interface does not implement a second set of Catan rules.

## What is implemented

### AI players

The **Balanced Catan AI** is the default custom player. It makes decisions with readable scoring rules and game-state checks. Its behavior covers:

- Opening settlement and road placement using production probabilities, resource coverage, and board context.
- Settlement and city goals, resource planning, and roads toward reachable settlement sites.
- Robber placement, development-card purchases and use, maritime trades, and forced discards.
- Conditional Longest Road play, useful port access, and guaranteed endgame builds reachable through limited maritime trades.

The browser also offers specialist versions: **City and Army**, **Harbor Trader**, **Road Baron**, and **Frontier Builder**. They adjust selected strategic priorities while sharing much of the balanced player's decision logic. **Adaptive Catan AI** is an experimental router that chooses among those profiles based on public game conditions. It is a heuristic program, not a trained neural network or reinforcement-learning agent.

### Evaluation and analysis

Python command-line tools run complete games, capture decision traces, and compare retained policies over chosen seeds and opponent lineups. Reports describe the matchup and sample, check action legality and completed games, and quantify uncertainty for paired comparisons. The analyzer can show the acting player, legal choices, state changes, private hands, and—in Adaptive games—the selected profile and its reason. Private-state traces are for debugging and demonstration.

### Browser play

The React/Vite client provides human-versus-AI games and a spectator mode where users choose two to four AI players and their models. Spectator speed is adjustable without interrupting the controls. The interface shows player model and color, trade contents, distinct settlement and city markers, award points, and end-of-game victory-point card totals. A local Flask server hosts the Catanatron web API, registers the project players, and stores browser-game state in a local SQLite database under ignored `results/`.

## Architecture

```mermaid
flowchart LR
    UI[React browser app] -->|HTTP actions and state| API[Flask API]
    CLI[Python runner and benchmarks] --> Engine[Catanatron engine]
    API --> Engine
    Engine -->|state and legal actions| AI[Project heuristic players]
    AI -->|selected legal action| Engine
    CLI -->|transcripts and results| Files[Local results]
    API -->|saved browser games| DB[(Local SQLite)]
```

The strategy is split across focused Python modules for opening placement, goals, expansion, trading, discarding, development cards, ports, Longest Road, and endgame planning. `catan_ai_player.py` combines these decisions into players that operate through Catanatron's player interface. `adaptive_player.py` adds the experimental router. The `web/` directory contains the React client; `web_server.py` wires the custom players into Catanatron's existing Flask API.

## What the results say

The project has run extensive complete-game comparisons, but results depend on opponent lineup, seed, seat order, and engine action ordering. Earlier focused experiments helped select the current heuristics; those results are documented in their individual reports and should not be presented as a general win rate.

The latest broad candidate screen found no reliable win-rate or average-point improvement for the five player profiles, so their current defaults were retained. The adaptive router's initial screen looked positive, but fresh-seed validation did not reproduce a gain. Balanced therefore remains the default, while Adaptive stays available for exploration. See the [model improvement report](MODEL_IMPROVEMENT_REPORT.md), [tournament matrix](TOURNAMENT_MATRIX_REPORT.md), and [adaptive router report](ADAPTIVE_ROUTER_REPORT.md) for methods and results.

The project's measurable outcome is an explainable player and a working evaluation workflow. It does not promise a particular win rate or claim that the experimental router is stronger than the balanced player.

## Scope and boundaries

- The game engine is Catanatron; the project extends it with custom player policies and interfaces.
- The AI uses explicit heuristics and selected strategy profiles, not model training, reinforcement learning, or general game-tree search.
- The browser setup is a local development service with a local database. It is not a public multi-user hosted service.
- Simulations and analyzer output are research and demonstration tools. Analyzer output includes hidden information unavailable to ordinary players.
- Detailed strategy results live in separate reports so that historical experiments remain available without defining the current state of the project.

## Demonstration path

1. Start the Flask API and React app using the instructions in the [root README](../README.md).
2. Play a browser game against the Balanced Catan AI and identify the player colors and models. Inspect an incoming trade before accepting or rejecting it.
3. Start a spectator game with two to four selected AI models; pause, resume, or change the turn speed.
4. Run `play_analysis.py` with a fixed seed to inspect a full game's decisions and outcomes.
5. Use one of the paired benchmark reports to explain what was compared, what the uncertainty allows us to conclude, and why the default strategy was retained.

The course-level requirements and their individual success criteria are in the [requirements specification](requirements/CatanAI_Requirements_Specification.docx). The [verification snapshot](REQUIREMENTS_VERIFICATION.md) maps those criteria to code, checks, and remaining demo evidence.
