# Port-aware settlement and expansion value

The AI now gives a modest bonus to a settlement that improves trade rates for
resources it produces in excess. The same site score feeds ordinary road
expansion, free roads, and fallback route selection. Opening placements and
the restored city/development priorities are unchanged.

For each resource, projected production includes existing buildings (cities
count twice) and the candidate settlement. Supply above the five-resource
average is treated as potential export production. The bonus is that surplus
multiplied by the improvement in cards received per exported card: for example,
`1/2 - 1/4` for a new matching 2:1 port. The combined bonus is capped at four dice
pips so that poor production sites do not receive an unlimited port premium.

Existing port rates are included. A duplicate port receives no additional value;
an existing 3:1 port reduces a new 2:1 port's premium. Ports for resources without
projected surplus receive no bonus. This is a production-based heuristic, not
a forecast of future trades or temporary hand surplus/robber effects.

`port_aware_expansion = True` enables the feature independently of the disabled
strategic-planning experiment. The analyzer records `port_bonus_pips` and prints
the port contribution when an ordinary settlement with a positive bonus is
chosen. This is one component of its score, not a claim about the sole reason.

## Evaluation

200 fresh seeds, **25000–25199**, per version against three ValueFunctionPlayers.
The previous player is frozen in `benchmarks/players/before_ports.py`, including
the retained bottleneck site policy and restored planning defaults. Each seed's
policies run in the same worker with native action ordering and Python hash seed
0. There was no parameter tuning on these results.

| Metric | Previous AI | Port-aware AI |
| --- | ---: | ---: |
| Wins / 200 | 124 | 124 |
| Win rate | 62.0% | 62.0% |
| Average final VP | 8.65 | 8.70 |
| Settlements acquiring a useful port after setup | 96 | 114 |
| 2:1 maritime trades | 166 | 184 |
| Total owned port types at finish, summed across games | 167 | 184 |

The observed win-rate difference is **zero**, with an approximate paired 95%
interval of **-1.4 to +1.4 percentage points**. Each policy alone won one paired
seed. No win-rate improvement or general equivalence is established. More port
acquisition and usage demonstrate the intended situational behavior; they are
not independent proof of greater playing strength. A useful port acquisition
means the site's port bonus was positive before placement, not that it was
subsequently used or uniquely caused the site choice.

All **400 games** completed without exceptions, illegal actions, or turn-limit
outcomes. **144 tests pass**, including specific/generic ports, existing rates,
city production, opponent ownership, site production, and integration with
settlement choice, road scores, and fallback paths. The analyzer's JSON/text
output also passed a smoke check.

These results apply to the tested matchup. Strategy changes can alter later
random draws; same-worker pairing reduces action-order variability but does
not ensure identical cross-process reruns. The paired interval uses the sample
standard error of per-seed win differences and is approximate.

## Reproduce

From `catan-ai`:

```sh
.venv/bin/python -m unittest discover -s tests
PYTHONHASHSEED=0 .venv/bin/python -m benchmarks.ports \
  --games 200 --seed 25000 --output results/ports-validation.json
```

Raw records are in ignored `results/`; source, tests, baseline, and report are
intended for version control. Historical combined-planning experiments explicitly
disable port scoring so their policy definitions do not silently change.
