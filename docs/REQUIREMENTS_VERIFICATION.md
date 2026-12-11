# Requirements verification snapshot

**Checked:** 2026-12-10. This snapshot maps the requirements in [the project specification](requirements/CatanAI_Requirements_Specification.docx) to current implementation and available evidence. “Demo needed” means the feature exists, but a completed live demonstration or its record is still needed for submission.

## Checks run

| Check | Expected | Actual | Result |
| --- | --- | --- | --- |
| `.venv/bin/python -m unittest discover -s tests` | All automated checks pass | 168 tests passed | Pass |
| `cd web && npm run build` | React/Vite production build succeeds | Build completed successfully | Pass |
| Browser API legal and illegal action scenario (`tests/test_web_api.py`) | A legal human move updates the game; an illegal move is rejected and a latest-state reload shows no state change | Legal move returned HTTP 200; illegal move returns HTTP 400; board, hand, prompt, turn, and legal actions remained unchanged after reload | Pass |
| Browser trade transfer scenario | An accepted trade transfers the offered resources to both players | Confirmed through a full game-engine interaction: the human's offered resource was exchanged for the AI's requested resource | Pass |
| Opening-score analyzer example (`play_analysis.py --seed 42 --max-decisions 1 --show-options`) | At least two candidate sites, score components, and selected highest-scoring site are displayed | Candidate list shows production, diversity, port, pair lookahead, and the selected highest score | Pass |

## Must-have requirements

| ID | Status | Evidence and remaining work |
| --- | --- | --- |
| M1 Engine integration | Pass | Uses Catanatron for game state, actions, and validation. The browser API scenario above accepts a legal action and rejects an illegal one without changing rule state. |
| M2 Complete AI games | Pass | Complete-game legality tests and larger benchmark runs are recorded in the evaluation reports; completed batches report no exceptions or turn-limit outcomes. |
| M3 Decision inputs | Pass | `play_analysis.py --show-options` records the current prompt, state context, and engine-listed choices, including forced decisions. |
| M4 Legal decisions | Pass | Full-game legal-action checks are in `tests/test_heuristic.py` and the strategy tests; evaluation reports also validate selected actions. |
| M5 Common Catan actions | Partial | The player handles the listed actions and tests/full games exercise them. The specification asks for a prepared scenario and expected state change for each action; that complete action-by-action record is not yet assembled. |
| M6 Built-in opponents | Pass | Evaluators use Catanatron `RandomPlayer` and `ValueFunctionPlayer`; results appear in benchmark reports. |
| M7 Automated simulations | Pass | `benchmarks/evaluate.py` and the strategy benchmarks accept game counts and seeds and run batches without human moves. |
| M8 Performance results | Pass | Evaluation outputs save per-game records and summaries including requested games, wins, and win rate. |
| M9 State-based decisions | Partial | State-based scoring is implemented and unit tested. The specification asks for two controlled states with different resource needs and repeated-choice evidence; that exact paired demonstration is not consolidated. |
| M10 Explainable heuristics | Pass | The analyzer now prints ranked opening settlement candidates with score components and marks the selected highest-scoring site. See `tests/test_opening.py` and the example command above. |
| M11 Strategic information | Partial | The strategy uses production, dice odds, locations, expansion, ports, resources, opponent positions/points, awards, and development cards. Evidence is spread across `docs/STATE_API.md` and feature reports; the requested factor-by-factor scenario record is still needed. |
| M12 Strategy versions | Pass | Current and frozen baseline policies can be selected in `benchmarks/evaluate.py`; reports label the compared versions. |
| M13 Measurable improvement | Pass | Paired reports exceed 200 games per version and report uncertainty, including `MODEL_IMPROVEMENT_REPORT.md` and `ADAPTIVE_ROUTER_REPORT.md`. They appropriately do not claim an unsupported general gain. |
| M14 Human play | Demo needed | The React/Flask game supports human-versus-AI play. Complete one browser game through to a winner and record that demonstration for the submission. |
| M15 Shared interface rules | Pass in API checks; capture the browser demo | Browser actions go through Catanatron. `tests/test_web_api.py` verifies legal action application, illegal action rejection, and unchanged state after fetching the latest state. For the submission, capture the corresponding browser refresh/live interaction if required. |
| M16 Baseline milestone | Pass | Retained runnable heuristic baselines are in `benchmarks/players/`; complete-game comparisons and legality checks use them. |

## Stretch requirements

| ID | Status | Evidence |
| --- | --- | --- |
| S1 Conditional Longest Road | Pass | `tests/test_longest_road.py` and `docs/LONGEST_ROAD_REPORT.md`. |
| S2 Port-aware expansion | Pass | `tests/test_ports.py` and `docs/PORT_EXPANSION_REPORT.md`. |
| S3 Trade-aware discarding | Pass | `tests/test_trade_discards.py` and `docs/TRADE_DISCARD_REPORT.md`, including the logged-hand example. |
| S4 Winning endgame sequence | Pass | `tests/test_endgame.py` and `docs/ENDGAME_REPORT.md`. |

## Submission priorities

The strategy and application do not need another broad feature or tuning pass based on current evaluations. Before submitting, assemble short evidence for M5, M9, and M11, then complete and record one human browser game for M14. These are demonstration and traceability gaps, not known failures in the core game engine or frontend build. The latest UI also exposes the full trade offer and final revealed victory-point card count; those interface details do not replace the outstanding assignment evidence above.

One design note in the original specification describes PostgreSQL and Docker Compose, while the implemented local service uses Catanatron's Flask stack with SQLite. Those were not explicit M1–M16 acceptance tests, but make sure the assignment does not expect the earlier planned deployment architecture.
