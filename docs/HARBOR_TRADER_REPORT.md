# Harbor Trader specialist

Harbor Trader is a separate heuristic archetype built on the balanced player.
It identifies the best matching resource and 2:1 port on the board, then gives
the port settlement and roads leading to it a small bonus. It retains the
balanced player's trading, robber, development-card, and endgame policies.

## Current policy

- Score each resource-specific port by its best access site: matching-resource
  production pips plus one quarter of the site's total production pips.
- Activate the Harbor Trader focus only when that score is at least **5**.
  Otherwise the player follows the shared opening and port heuristics.
- Give production of the focus resource no extra opening multiplier. Screening
  found that biasing production toward the port resource by itself did not help.
- Add **4 pips** of value to an unowned settlement site on the selected 2:1
  port. The opening scorer and later settlement/road scorer both use this
  bonus. The bonus stops after acquiring a matching port.
- Use the normal legal maritime trade actions and the shared goal-preserving
  bank-trade policy. The improved 2:1 rate makes more trades available without
  changing the trade rules.

## Screening

All screens used matching seeds and seats against three ValueFunctionPlayers;
every chosen action was checked for legality.

The initial 100-game screen showed that the stronger combined production and
port bias increased trades and port access but did not improve wins. On seeds
23000–23099, the balanced player won 61 games, Harbor Light won 54, Harbor
Default won 57, and Harbor Strong won 52. Strong settings were rejected.

An ablation on seeds 23100–23199 compared the two parts separately:

| Policy | Wins / 100 | Average VP | Matching 2:1 port held | All 2:1 ports held | Maritime trades |
| --- | ---: | ---: | ---: | ---: | ---: |
| Balanced | 58 | 8.44 | — | 44 | 523 |
| Resource focus only | 55 | 8.40 | 19 | 43 | 574 |
| Port focus only | 61 | 8.52 | 43 | 72 | 569 |
| Resource and port focus | 58 | 8.58 | 46 | 68 | 670 |

Port focus only was selected for conditional screening. On seeds 25000–25099,
the always-on and selective variants each won 68 games versus 65 for balanced.
The selective five-pip cutoff had the highest average VP among the tied
variants (9.00), so it was selected before fresh-seed validation.

## Fresh-seed validation

The selected Harbor Trader and balanced player were compared on seeds
26000–26299 against three ValueFunctionPlayers:

| Policy | Wins / 300 | Win rate (95% Wilson interval) | Average VP | Matching 2:1 port held | All 2:1 ports held | Maritime trades |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Balanced | 174 (58.0%) | 52.3–63.4% | 8.710 | — | 153 | 1,720 |
| Harbor Trader | 176 (58.7%) | 53.0–64.1% | 8.697 | 92 | 199 | 1,806 |

Harbor Trader won 22 paired seeds that balanced lost; balanced won 20 paired
seeds that Harbor Trader lost. The paired difference is **+0.7 percentage
points**, with an approximate 95% interval of **-3.6 to +4.9 points**. The
sample does not establish a general win-rate improvement. It reached more
2:1 ports and made more maritime trades while scoring almost the same average
VP.

All 600 validation games completed without illegal actions or turn limits.
Harbor Trader is a competitive, board-dependent alternative in this matchup,
not a proven upgrade. Performance against other specialists and human players
is not established.

## Reproduce

```sh
PYTHONHASHSEED=0 .venv/bin/python -m benchmarks.harbor_trader \
  --games 100 --seed 25000 --policies balanced harbor-port harbor-selective harbor-highbar \
  --output results/harbor-trader-conditional-screen.json
PYTHONHASHSEED=0 .venv/bin/python -m benchmarks.harbor_trader \
  --games 300 --seed 26000 --policies balanced harbor-selective \
  --output results/harbor-trader-conditional-validation.json
```

Raw per-game results are stored under ignored `results/`.
