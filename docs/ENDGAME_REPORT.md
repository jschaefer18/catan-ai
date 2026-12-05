# Guaranteed endgame finishes

Before normal post-roll priorities, the AI checks whether it can win with a
settlement/city build, preceded by at most **two bank or port trades**. It checks
only when our actual points are one short of the target. Breadth-first search
prefers fewer trades, uses engine-generated legal actions, and verifies the
winning result on copied games. It replans after each executed action.

This fixes the example with nine points, an available settlement site, five
brick, one sheep, one wheat, and one ore: exchange four brick for wood and build,
rather than spend the sheep/wheat/ore on a random development card.

No player-trade acceptance, dice roll, robbery, or development-card draw is
assumed. Port rates, bank availability, and piece/placement restrictions come
from the engine. Tests confirm the search does not change the live resources,
board, action history, or random stream. Earlier-game and forced decisions skip
the search. Existing winning Knight and Longest Road behavior remains available
when this check finds no winning building line.

The analyzer prints `Guaranteed winning line: ...` and includes the requested
sequence in each decision's JSON `winning_plan` field. The flag
`endgame_finisher = True` enables the feature.

## Evaluation

**200 fresh seeds, 26000–26199, per version**, against three ValueFunctionPlayers,
normal action order, Python hash seed 0, same worker for each seed's two policies.
The control is retained in `benchmarks/players/before_endgame.py`, including port
scoring and the restored planning defaults. No thresholds were tuned on results.

| Metric | Previous AI | Endgame finisher |
| --- | ---: | ---: |
| Wins / 200 | 130 | 131 |
| Win rate | 65.0% | 65.5% |
| Average final VP | 8.920 | 8.875 |

One paired seed (26088) was won only by the new policy; none were won only by
the baseline. The observed difference is **+0.5 percentage points**, with an
approximate paired 95% interval of **-0.5 to +1.5 points**. **No general win-rate
improvement is established.** This normal interval is especially approximate
with only one discordant pair; the modest sample supports a concrete behavior
fix rather than a strong population-level performance claim.

The check selected a winning line in 86 games, including a line with bank/port
trading in 51. Most such games were also eventually won by the baseline. These
activation counts do not equal rescued wins or prove the chosen line was the
only possible winning strategy.

All **400 games** completed without illegal decisions, exceptions, or turn limits.
**153 tests pass**, including the missed-win example, two-trade city finishes,
2:1 port rates, immediate-build priority, bank shortages, bounded search,
random-stream preservation, replanning, and analyzer output.

Results apply to this matchup. Strategy changes can change subsequent random
draws. Same-worker pairing reduces action-order confounding; native ordering
can still vary across processes, so a seed alone is not an exact replay promise.
Historical port and combined-planning experiments retain their previous policies.

## Reproduce

From `catan-ai`:

```sh
.venv/bin/python -m unittest discover -s tests
PYTHONHASHSEED=0 .venv/bin/python -m benchmarks.endgame \
  --games 200 --seed 26000 --output results/endgame-validation.json
.venv/bin/python play_analysis.py --seed 26088 --output results/endgame-example.txt
```

Raw records and example transcripts are generated under ignored `results/`.
