> Layout note: the current commands are in [the project README](../README.md). Historical scripts and snapshots were moved to the local ignored `experiments/archive/` directory; raw JSON results are under `results/`.

# Opening weight tuning

Selected default: diversity bonus **3 pips**, repeated-resource penalty **1** (`high_diversity`). This is the best completed validation result when ranked by wins, then average VP. It tied the original win rate; the small VP advantage is not proof of an improvement.

## Method

Only opening diversity and repeated-resource weights varied. Scarcity, demand, ports, pair lookahead and later-game decisions remained fixed. Initial road scores also use the opening weights. Python hash seed was fixed at zero. Original settings are frozen in `pre_tuning_opening.py` and `pre_tuning_player.py`.

13 weight configurations plus the older simple opening were screened on seeds 1000–1099, 100 games each against three ValueFunctionPlayers. The coarse screen favored higher diversity, so three additional strong-diversity settings and four settings near the original were checked. The two coarse finalists and original then completed 500 validation games each on fresh seeds 10000–10499. A further validation of the fine-pass finalist was stopped at the user's request; incomplete runs are excluded.

2,900 full experiment games completed: 1,400 tuning + 1,500 validation. No exceptions or turn-limit games occurred in these completed batches. The later KeyboardInterrupts are intentional cancellations, not policy failures.

## Completed validation

| Policy | Diversity pips | Repeat penalty | Wins / 500 | Average VP | Initial production | Resource types |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| high_diversity | 3.0 | 1.0 | 60 (12.0%) | 6.146 | 0.550 | 4.620 |
| original | 2.0 | 1.0 | 60 (12.0%) | 6.090 | 0.559 | 4.454 |
| strong_complement | 3.0 | 2.0 | 56 (11.2%) | 6.200 | 0.547 | 4.650 |

Selected setting gained wins on 15 seeds and lost wins on 15 seeds versus the original (paired p=1.000). Its win rate is tied, not demonstrated superior. It is used at the user's request to stop tuning and adopt the best completed result. More diversity improves coverage at a slight production cost.

## Tuning results (not validation)

| Configuration | Diversity pips | Repeat penalty | Wins / 100 | Average VP |
| --- | ---: | ---: | ---: | ---: |
| strong_complement | 3.0 | 2.0 | 20 | 6.69 |
| high_diversity | 3.0 | 1.0 | 20 | 6.54 |
| diversity_five | 5.0 | 1.0 | 19 | 6.44 |
| diversity_four | 4.0 | 1.0 | 19 | 6.43 |
| fine_diversity_high | 2.5 | 1.0 | 18 | 6.39 |
| fine_repeat_high | 2.0 | 1.5 | 18 | 6.22 |
| original | 2.0 | 1.0 | 17 | 6.19 |
| fine_diversity_low | 1.5 | 1.0 | 14 | 6.21 |
| fine_repeat_low | 2.0 | 0.5 | 14 | 6.11 |
| simple_opening | old policy | old policy | 12 | 5.78 |
| no_repeat_penalty | 2.0 | 0.0 | 9 | 5.94 |
| balanced | 1.0 | 0.5 | 9 | 5.77 |
| light_diversity | 0.5 | 0.25 | 7 | 5.43 |
| production | 0.0 | 0.0 | 6 | 5.21 |

## Reproduce

```sh
PYTHONHASHSEED=0 PYTHONPATH=. .venv/bin/python experiments/archive/tune_opening.py --configs original high_diversity strong_complement --games 500 --seed 10000 --stage validation --output validation.json
PYTHONPATH=. .venv/bin/python experiments/archive/analyze_opening_tuning.py validation.json
```

Defaults are active in `opening.py`. `OpeningWeights` exposes both parameters without changing scoring code. Results apply to this opponent mix and fixed later-game policy, not every Catan opponent or a globally optimal opening.
