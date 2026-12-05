# Model improvement screen

## Decision

None of the tested candidate policies showed a reliable win-rate or average-VP
improvement over its current model. **Keep all five current model defaults.**
The candidate definitions remain in the benchmark for future comparisons; the
City and Army Knight-progress hook defaults to its old score of 15, so current
play behavior is unchanged.

## Method

Each current policy was paired with one targeted candidate in the full
seven-player roster: the five Catan AI models, ValueFunctionPlayer, and
RandomPlayer. For each focal model, the experiment covered all 20 combinations
of three opponents and all 24 input player orders (480 matched games per
version). Each before/after pair used the same board seed, lineup, and input
order. Actual engine seats were balanced at 120 per seat for each model. The
global random generator was reset before each paired game. All chosen actions
were validated against the engine's legal actions; there were no illegal
actions or turn-limit games.

The 24 seat orders for each opponent lineup share one board seed, so the
uncertainty intervals below are clustered by **20 lineup-and-board blocks**,
not calculated as if all 480 games were independent. The paired win-rate
interval uses block means of the after-minus-before win indicator. It is an
approximate 95% interval; the 20 blocks limit precision.

## Results

| Model | Candidate change | Wins before → after | Paired win-rate change (95% block interval) | Average VP change (95% block interval) |
| --- | --- | ---: | ---: | ---: |
| Balanced Catan AI | Monopoly threshold 4 → 3 | 179 → 176 / 480 | -0.6 pp (-1.5 to +0.3) | -0.019 (-0.062 to +0.024) |
| City and Army | Knight progress score 15 → 40 | 165 → 166 / 480 | +0.2 pp (-0.2 to +0.6) | +0.002 (-0.020 to +0.025) |
| Harbor Trader | Minimum port-site score 5 → 7 | 179 → 181 / 480 | +0.4 pp (-1.7 to +2.5) | +0.008 (-0.048 to +0.064) |
| Road Baron | Road-race gap 99 → 3; income gate 0 → 3 pips | 166 → 158 / 480 | -1.7 pp (-4.1 to +0.8) | -0.050 (-0.131 to +0.031) |
| Frontier Builder | Expansion goal until 3 settlements, then city/army goal | 133 → 135 / 480 | +0.4 pp (-2.2 to +3.0) | -0.019 (-0.127 to +0.090) |

### Model-specific effects

- **Balanced:** the lower Monopoly threshold did not increase Monopoly plays
  (132 before and after). It produced three fewer wins and a small VP decline.
  Keep the threshold at four.
- **City and Army:** Knight plays increased from 937 to 939 and Largest Army
  finishes from 120 to 121. One game changed from a loss to a win, with no
  reverse change. The win-rate and VP intervals still include no effect; keep
  the existing Knight score.
- **Harbor Trader:** the higher site cutoff nearly removed target-port access
  (113 games to 7) and reduced mean specific 2:1 ports from 0.519 to 0.392.
  The tiny observed win/VP gains do not justify losing the intended port focus.
  Keep the current cutoff of five.
- **Road Baron:** the tighter race and income gates reduced Longest Road holds
  from 235 to 218 and average route length from 6.06 to 5.76. Wins and VP also
  moved down, though the intervals include no population-level effect. Keep
  the current aggressive race settings for this specialist.
- **Frontier Builder:** the staged goal policy built 27 more cities (651 to
  678), while building 24 fewer settlements (1,905 to 1,881) and buying 19
  fewer development cards (1,669 to 1,650). Wins changed by two and average VP
  declined slightly; this candidate did not produce a clear improvement. Keep
  the current expansion goal policy.

## Reproduce

From `catan-ai`:

```sh
PYTHONHASHSEED=0 .venv/bin/python -m benchmarks.model_improvements \
  --seed 32000 --workers 4 --output results/model-improvements.json
```

Raw paired records are stored under ignored `results/`.
