# Specialist round robin

The four specialist heuristics played 100 four-player games against each
other. Every game included one City and Army, one Harbor Trader, one Road
Baron, and one Frontier Builder. Seeds were 27000–27099; each specialist was
assigned exactly 25 games in each seat. Every chosen action was checked for
legality.

| Specialist | Wins / 100 | Win rate | Average VP | Largest Army | Longest Road | Average road length | Focused 2:1 port held |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| City and Army | **30** | **30%** | **7.80** | 28 | 17 | 4.60 | — |
| Road Baron | 28 | 28% | 6.96 | 19 | **37** | **6.01** | — |
| Harbor Trader | 24 | 24% | 7.09 | 23 | 20 | 4.67 | 25 |
| Frontier Builder | 18 | 18% | 6.84 | 15 | 25 | 5.17 | — |

All 100 games ended with a winner; no turn limits or illegal actions occurred.
City and Army won the most games, while Road Baron nearly tied it and led in
Longest Road as intended. Harbor Trader reached its focused port in a quarter
of games. The two-win gap between City and Army and Road Baron is too small in
this sample to establish a reliable strength ranking.

The results are specific to this four-specialist matchup. Each strategy's
relative performance may change against different player mixes or humans.

## Reproduce

```sh
PYTHONHASHSEED=0 .venv/bin/python -m benchmarks.specialist_round_robin \
  --games 100 --seed 27000 --output results/specialist-round-robin.json
```

Raw per-game results are stored under ignored `results/`.
