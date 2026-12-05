# Bottleneck-aware building and expansion

**Current default:** the combined planning/purchase-protection experiment is
now disabled. The previous decision flow is restored; only bottleneck-aware
settlement valuation remains enabled. The benchmark below explicitly enables
all three features to preserve the historical experiment. The retained site
policy alone has not been validated for a win-rate improvement.

Implemented all three changes identified in the supplied seed-42 transcript:

- Settlement scores reward new supply of underproduced resources. The bonus
  scales with the site's production, caps at four new pips, and fades when our
  existing supply reaches three pips. Existing cities count twice.
- Development purchases preserve nearby settlement plans, particularly those
  relieving a bottleneck. A trade toward a building also protects its ingredients
  for the rest of that turn when the goal is at most two cards short. Purchases
  that preserve the required ingredients remain allowed.
- A bottleneck-relieving settlement route can compete with an unfunded city
  upgrade. The route must require at most three new roads and be no more than
  two missing cards farther away than the city. Funded cities and building
  goals within two points of victory retain priority. Trading, discarding, and
  resource-gaining cards use the selected route's complete resource target.

The analyzer explicitly shows when expansion is selected instead of the city.
The opening-placement strategy and trading policy were held constant. The
control is the current player from the supplied log, including adaptive trading,
retained in `benchmarks/players/before_bottlenecks.py`. It is not the earlier
pre-trading player. Shared helpers opt into new behavior only for the new player.

## Checks against the supplied game

Reconstructed the actual game through decision 281 by applying every recorded
action and dice/card/robbery outcome, with engine legality validation:

| Position | New behavior |
| --- | --- |
| 40: city goal exists, no wood production | Select an expansion target at node 6 while the city is still available. |
| 213–214: two consecutive card purchases | Allow the first purchase, which preserves the settlement ingredients; block the second, which spends the last sheep. |
| 267: just traded for sheep | Preserve the settlement ingredients instead of immediately buying a card. |
| 281: settlement 0 chosen over 6 | Choose node 6, adding wood production instead of more brick. |

These are checks at the same historical states, not a claim that an altered
policy would subsequently experience the same dice rolls or win sooner.

## Win-rate comparison

An initial two-road implementation on seeds 23000–23199 returned 117/200 wins
for the control and 116/200 for the candidate. Log reconstruction then exposed
that a closer noncritical site could hide a three-road bottleneck route. The
planner was corrected to compare bottleneck-relieving routes explicitly.

Final evaluation used **200 fresh seeds, 24000–24199, per version**, against
three original ValueFunctionPlayers. Each seed's two policies run in the same
worker, with normal engine action order and Python hash seed 0. Every chosen
action is checked for legality. No further policy tuning followed these results.

| Metric | Previous AI | All three changes |
| --- | ---: | ---: |
| Wins / 200 | 113 | 112 |
| Win rate | 56.5% | 56.0% |
| Average final VP | 8.635 | 8.515 |
| Settlements built, including setup | 803 | 826 |
| Cities built | 403 | 432 |
| Development cards bought | 931 | 680 |
| Held Largest Army at finish | 96 | 69 |
| Cards discarded | 2,369 | 2,736 |

The observed win-rate change is **-0.5 percentage points**, with an approximate
paired 95% interval of **-7.5 to +6.5 points**. The candidate alone won 25 paired
seeds and the control alone won 26. **No win-rate improvement is established**;
the sample also cannot establish equivalence or rule out meaningful regression.

More buildings and less development spending illustrate the policy tradeoff;
the combined experiment does not isolate each feature's causal effect. Both
versions completed all 200 games without illegal decisions, exceptions, or turn
limits. Results apply to this matchup, not human players. Native action order
can still vary between processes; same-worker pairing improves the comparison
without guaranteeing identical reruns. Changed strategies can alter later draws.

All three experimental features can be enabled through `strategic_planning = True`; this is no longer the default. They improve
the specific logged decisions, but should not be described as a stronger player
on current evidence. The baseline is retained for comparison. **135 tests pass**,
including the logged site choice, protected purchases, three-road competition,
funded-city priority, near-victory priority, and complete-game legality checks.

## Reproduce

From `catan-ai`:

```sh
.venv/bin/python -m unittest discover -s tests
PYTHONHASHSEED=0 .venv/bin/python -m benchmarks.bottlenecks \
  --games 200 --seed 24000 --output results/bottlenecks-final-validation.json
.venv/bin/python play_analysis.py --seed 42 --output results/planning-analysis.txt
```

Raw results and sample transcripts remain in ignored `results/`. The report,
source, tests, and baseline snapshot are intended for version control.
