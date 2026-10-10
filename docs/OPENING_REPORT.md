> Layout note: the current commands are in [the project README](../README.md). Historical scripts and snapshots were moved to the local ignored `experiments/archive/` directory; raw JSON results are under `results/`.

# Opening evaluation

100 games per version against three ValueFunctionPlayers, seeds 100–199. Only setup settlement and road decisions changed; later decisions use the same trading/robber/building policy.

| Metric | Previous opening | Board-aware opening |
| --- | ---: | ---: |
| Wins | 10/100 | 10/100 |
| Average final VP | 5.34 | 5.81 |
| Initial expected cards/roll | 0.594 | 0.563 |
| Initial resource types | 4.01 | 4.36 |
| Starts with wheat and ore | 60/100 | 87/100 |

No exceptions or turn-limit games. Stronger resource coverage came at the cost of about 5.2% raw production. Equal win counts do not establish equivalent policies, and the points difference is preliminary. The scarcity, coverage, port, pair-planning and initial-road contributions have not been tested independently. Keep the old policy available and evaluate on fresh seeds before tuning.

## Example board: seed 100

Supply below sums dice probabilities over resource hexes; pip units multiply that sum by 36. Larger scarcity weight means scarcer supply. Demand adjustments and diversity are separate terms.

| Resource | Board supply in pips | Scarcity weight |
| --- | ---: | ---: |
| WOOD | 8.0 | 1.450 |
| BRICK | 12.0 | 0.967 |
| SHEEP | 15.0 | 0.773 |
| WHEAT | 10.0 | 1.160 |
| ORE | 13.0 | 0.892 |

Actual opening placements:

| Pick | Node | Weighted production | Diversity | Port bonus |
| --- | ---: | ---: | ---: | ---: |
| 1 | 2 | 0.272 | 0.167 | 0.000 |
| 2 | 22 | 0.231 | 0.111 | 0.006 |

The first pick also uses a discounted complementary-second-pick term, not included in the component columns above. Raw game-by-game data is in `opening_evaluation_results.json`. Run `evaluate_opening.py` to repeat the comparison. Engine action ordering can vary across Python processes; seeded benchmark runs should be treated as samples rather than perfectly identical reruns.

## Next experiments

- Compare scarcity alone, diversity alone, and ports alone against the preserved player to identify which terms help.
- Tune production-versus-diversity on one seed set and evaluate on a separate seed set.
- Inspect low-production/high-coverage openings and compare city timing, expansion and resource shortages before changing weights.
- Treat nearby port opportunities as speculative until later road selection explicitly pursues them.
