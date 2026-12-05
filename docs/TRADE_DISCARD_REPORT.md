# Preserve a building-plus-trade bundle when discarding

The supplied seed-42 log exposed a missed opportunity at decisions 368–374
(turn 83). RED held **3 brick, 6 sheep, 5 wheat**, had a reachable settlement
site, and had to discard seven cards. The previous policy spread the retained
surplus across resources, ending with **2 brick, 2 sheep, 3 wheat** and no way
to acquire the missing wood through a bank trade.

The new policy can retain **1 brick, 5 sheep, 1 wheat**, trade four sheep for
wood, and pay for the settlement. Reconstructing the actual log through the
discard phase confirmed these exact old/new retained hands, with engine action
validation. A separate engine-driven test executes the trade and settlement.

## Policy

If the selected resource goal is not funded, check whether a retained hand can
fund it after **one bank/port exchange**. For each missing resource and possible
export, reserve `goal + trade payment - received card`. The reservation must be
available in our current hand and fit after **all remaining discards**. Use the
actual 4:1, 3:1, or 2:1 rate and current bank availability. Prefer cheaper bundles,
then exports with higher own production. Recompute at each discard.

Funded goals retain their ordinary reservation. If no exchange bundle fits,
the existing discard policy applies. No multi-trade search, opponent-hand
inspection, or broader building/development priority changes were introduced.
The bank is checked at decision time; opponents may still steal cards or change
bank supply before our next turn, so preservation is an opportunity, not a
guaranteed future build.

The independent flag is `trade_aware_discards = True`. The analyzer prints
`Preserving trade bundle: ...` and stores `discard_trade_bundle` in JSON.
Historical snapshots opt out by default, and older benchmarks retain their
original policy definitions.

## Evaluation

200 fresh seeds, **27000–27199**, per version against three ValueFunctionPlayers,
native engine action order, Python hash seed 0, both policies for a seed in the
same worker. The control is `benchmarks/players/before_trade_discards.py` and
includes port valuation, the endgame finisher, and restored planning defaults.

| Metric | Previous AI | Trade-aware discarding |
| --- | ---: | ---: |
| Wins / 200 | 119 | 122 |
| Win rate | 59.5% | 61.0% |
| Average final VP | 8.455 | 8.485 |
| Maritime trades | 1,162 | 1,176 |

The observed gain is **1.5 percentage points**. Three paired seeds changed from
losses to wins; none changed from wins to losses. The approximate paired 95%
normal interval is **-0.2 to +3.2 points**. With so few discordant pairs this
interval is especially approximate: **no general win-rate improvement is
established**. No thresholds were tuned on these outcomes.

All **400 evaluation games** completed without illegal decisions, exceptions,
or turn limits. **159 tests pass**, covering the logged discard sequence and
subsequent building, port rates, bank shortage, insufficient retained capacity,
funded-goal preservation, and fallback behavior. The analyzer example also
verifies both its displayed reservation and retained hand.

Results apply to the tested matchup. Matching seeds share initial boards/seats,
but strategies can alter later random draws. Same-worker pairing reduces
action-order differences without guaranteeing exact cross-process reruns.

## Reproduce

From `catan-ai`:

```sh
.venv/bin/python -m unittest discover -s tests
PYTHONHASHSEED=0 .venv/bin/python -m benchmarks.trade_discards \
  --games 200 --seed 27000 --output results/trade-discards-validation.json
```

Raw results, reconstructed-log checks, and the constructed analyzer example are
local generated files under ignored `results/`. Source, tests, snapshot, and
this report are intended for version control.
