# Trading policy comparison

## Why the old opponents reject offers

The local `ValueFunctionPlayer.decide()` simulates each single legal action and
scores the resulting state. `ACCEPT_TRADE` only registers willingness to trade;
the resources move later, on `CONFIRM_TRADE`. Its value function does not score
pending acceptances, so accepting and rejecting have the same value. Rejection
is first in the engine's action list, and ties preserve the first action.

A focused test confirms equal scores for a beneficial offer, rejection by the
original player, and acceptance by an explicitly trade-aware responder. Thus
rejection in the original benchmark is **not evidence that our offer is unfair**.
The old CatanAI already offers either one or two surplus cards for one card;
resource counts alone also do not establish fairness.

The engine and original opponent are unchanged. A separate benchmark-only
`TradeAwareValuePlayer` keeps normal ValueFunction decisions but evaluates
the proposed resource transfer when responding to a trade. It accepts if the
exchange reduces its own feasible goal shortage without spending reserved
ingredients, and declines to help a proposer at eight or more visible points
(for a ten-point game). It is a synthetic opponent, not a human-negotiation model.
Neither opponent population generates outgoing offers, so incoming-response
improvements are unit-tested rather than isolated by these win-rate experiments.

## Policies

The prior player is frozen in `benchmarks/players/before_trading.py`. The historical
no-building-goal experiment now imports that snapshot.

| Policy | Outgoing behavior |
| --- | --- |
| Baseline / `legacy` | Previous first-match 1:1 then 2:1 offers, at most two per turn, then bank/port trades. |
| `bank-only` | Make no player offers; use legal bank/port trades toward the goal. |
| `generous` | Prefer giving 2, then 3, then 1 surplus cards for one needed card. Never offer as many cards as our own applicable bank/port rate. |
| `adaptive` | Rank resource pairs using public opponent production, try 1:1 then 2:1, and pause offers for two table rounds after three entirely rejected offers. Resume probing afterward. |

All new policies preserve the current resource goal, including fallback
road-plus-settlement plans. Player offers are limited to two per turn. Generous
and adaptive policies skip asking for a resource when the public bank count and
our own hand show that opponents collectively hold none (standard 19-card bank).
The website version makes at most one player offer per turn, and only when its
current build goal is missing two or fewer cards; bank and port trades remain
available while it is farther from the goal.
Adaptive ranking favors giving a resource the recipient produces less readily
in exchange for one it produces more readily. This is a production heuristic,
not knowledge of an individual opponent's hand or an acceptance-probability model.
Domestic offers go to the whole table: the AI checks whether at least one
opponent could hold the requested resource, not whether the first responder does.

The new policies also evaluate incoming offers by their actual proposed transfer,
preserve reserved resources, and refuse to confirm a trade with an accepter
within two visible points of victory. Incoming responses require reducing our
goal shortage; they do not attempt full opponent-win prediction.

Rejection learning counts only distinct **other players**. The local engine can
ask the proposer to respond to its own offer while traversing seats; that extra
callback is rejected and excluded from opponent response metrics. No engine
trade-flow changes were made.

## Experimental design

The first exploratory screen used seeds 17000–17099. A corrected screen used
18000–18099 after excluding self-responses from rejection learning and metrics.
Each screen ran 100 games per policy against each of the two opponent setups.

Corrected screen wins out of 100:

| Policy | Original ValueFunction opponents | Trade-aware ValueFunction opponents |
| --- | ---: | ---: |
| Baseline | 63 | 73 |
| Bank-only | 63 | 67 |
| Generous | 62 | 73 |
| Adaptive | 65 | 67 |

These screens used separate worker tasks per policy. Native action ordering can
vary across processes even with Python's hash seed fixed, so they are exploratory.
A 20-seed same-process diagnostic on seeds 20000–20019 found identical baseline
and bank-only win/VP outcomes against the always-rejecting opponents.

To improve pairing, final validation assigns **all policies for a seed to the
same worker** and retains native engine action order. It uses **500 fresh seeds,
21000–21499**, per policy per opponent setup, Python hash seed 0 and four workers
per setup. The earlier split-worker validation starting at seed 19000 was
interrupted before completion and is excluded from reported results.

Every chosen action is checked for legality. Exceptions fail the run. Reports
include wins, VP, seat, turn limits, runtime, outgoing offers, accepted/rejected
opponent responses, and completed trades. An acceptance is not a completed trade:
several players may accept, and the proposer may cancel.

Paired intervals compare per-seed win-indicator differences with the baseline.
They are approximate, individual 95% normal intervals, not adjusted for multiple
policy comparisons. Matching seeds share initial maps and seats; strategy
changes can alter later random draws. Same-worker pairing reduces action-order
confounding but does not make every cross-process rerun an exact replay.

## Run the experiments and inspect a game

From `catan-ai`:

```sh
.venv/bin/python -m unittest discover -s tests
PYTHONHASHSEED=0 .venv/bin/python -m benchmarks.trading \
  --games 500 --seed 21000 --opponent value \
  --output results/trading-value-paired-validation.json
PYTHONHASHSEED=0 .venv/bin/python -m benchmarks.trading \
  --games 500 --seed 21000 --opponent trade-aware \
  --output results/trading-aware-paired-validation.json
.venv/bin/python play_analysis.py --opponent trade-aware --trading-policy adaptive \
  --output results/trading-analysis.txt
```

The analyzer's policy flag changes RED only; its opponent flag explicitly selects
the different responder. Raw JSON remains in ignored `results/`; source, tests,
frozen baselines, and this report are intended for version control.
