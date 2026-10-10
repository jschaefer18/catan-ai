> Layout note: the current commands are in [the project README](../README.md). Historical scripts and snapshots were moved to the local ignored `experiments/archive/` directory; raw JSON results are under `results/`.

# Local Catanatron state APIs

Verified from `../catanatron/catanatron/catanatron/{state.py,state_functions.py,models/board.py,models/map.py}`.

| Information | API |
| --- | --- |
| Player key | `state_functions.player_key(state, color)`; seats are shuffled, RED is not always P0 |
| Resources | `player_num_resource_cards(state, color, resource)`; omit resource for total |
| Points | `get_visible_victory_points(state, color)`; `get_actual_victory_points` includes hidden cards |
| Settlements/cities | `state.buildings_by_color[color][SETTLEMENT or CITY]` |
| Opponent positions | `state.board.buildings`: node → `(color, building_type)` |
| Roads | `state.board.roads`: edge → color; contains both orientations, deduplicate counts |
| Legal building locations | Filter `playable_actions` by `ActionType`; settlement/city value is node ID, road value is edge |
| Board legality | `board.buildable_node_ids(color, initial_build_phase=state.is_initial_build_phase)` and `board.buildable_edges(color)`; actions also enforce affordability/prompt rules |
| Tiles | `board.map.adjacent_tiles[node_id]`; tile fields: `resource`, `number`, `id`, `nodes` |
| Expected production | `board.map.node_production[node_id]`: resource → expected cards per roll for a settlement |
| Dice probabilities | `models.map.number_probability(number)` |
| Ports | `board.map.port_nodes`: resource → nodes; None means 3:1; `board.get_player_port_resources(color)` |
| Longest Road | `get_longest_road_color(state)`; player field `{key}_LONGEST_ROAD_LENGTH` |
| Largest Army | `get_largest_army(state)` returns `(color, played_knights)` or `(None, None)` |
| Development cards | `player_num_dev_cards(state, color)`; individual player fields `{key}_{card}_IN_HAND`, `{key}_PLAYED_{card}` |

Functions are in `catanatron.state_functions` unless noted. Constants are in `catanatron.models.enums`. Hidden opponent hands are exposed by the engine; this heuristic uses public buildings/map information only.

## Scoring

Settlement score = total expected production + new resource types / 36. New types are those absent from the player's existing production. One new type is worth one dice pip; the first settlement also benefits from diversity. City upgrades maximize extra production. Ties retain action order. Other decisions retain baseline behavior.

Production ignores current robber blocking. Ports, expansion, resource weights, trading, robber placement and development-card choices remain future work.

## Robber heuristic

`CatanAIPlayer.robber_score(game, action)` scores legal `(coordinate, victim)` moves. Only public map data, building types, and visible victory points are used; hidden hands and hidden VP cards are not inspected.

- Blocked production: dice probability × adjacent building multiplier (settlement 1, city 2).
- Opponent with a two-point lead over every other player, or visible points at least `vps_to_win - 1`: blocked output receives triple weight.
- Own blocked output: subtract four times its production.
- Shared tiles: add 1/36 per distinct opponent producing on the tile.
- Ore/brick control: if our share of occupied expected production is at least 2/3, double the ordinary opponent-production contribution on rival tiles with probability at least 3/36. No bonus if we also produce on that tile. This is resource denial, not the Monopoly development card.
- Stealing: add 1/36 for an available victim, plus 1/36 if that victim meets the leader rule. Legal actions already determine who can be robbed.

These contributions add together. Targeting a leader is a strong preference, not an unconditional rule: severe self-blocking or enough shared opponent output can outweigh it. The dice threshold uses probability, not numeric roll magnitude: 4/10, 5/9, and 6/8 qualify; 11/12 do not. Control is measured across currently occupied production, weighted for cities and dice numbers, rather than number of resource hexes or nodes.

Defaults are deliberately explicit initial assumptions, not tuned optimal parameters. Controlled scenarios verify shared tiles, runaway/near-winning leaders, dice probabilities, cities, self-blocking, resource-control share, victim choice, and no-victim moves. The previous settlement/city player is preserved in `pre_robber_player.py` for comparison.

```sh
.venv/bin/python -m unittest discover -s tests
PYTHONPATH=. .venv/bin/python experiments/archive/evaluate.py --comparison pre-robber --games 500 --seed 100 --output robber_evaluation_results.json
```

Evaluate on fresh seeds before tuning weights. Stronger opponents and comparisons with individual bonuses disabled are needed to judge each strategy; win rate against RandomPlayers cannot establish optimal play.

## Goal-based trading

`build_goal()` prioritizes a settlement when a legal board location is reachable and a settlement piece is available; otherwise it targets a city if an upgrade location and city piece exist. This is an initial rule, not a search for the globally best building.

`choose_trade()` reserves the chosen building's cost. It offers one or two surplus cards for one missing card, with at most two distinct offers per turn. Rejected offers are not repeated indefinitely. Once the offer budget is exhausted (or no new offer is possible), it chooses a legal bank/port trade that reduces the goal's missing-card count without creating a shortage in another required resource. Cheaper eligible trades win ties. Offered resources come only from our own hand; opponent hidden hands are never inspected.

Player offers are `OFFER_TRADE` actions with a ten-element tuple (five offered counts, five requested counts, in `RESOURCES` order). The engine explicitly allows constructing these during our post-roll turn even though they are absent from `playable_actions`. Use `is_valid_action` from the module `catanatron.game`, rather than membership alone, to validate decisions. The player confirms an accepted offer, preferring the accepter with fewer visible points. Incoming offers still use the existing fallback (reject); negotiation beyond these capped outgoing offers remains future work.

Immediate legal settlements/cities take precedence over trading. While waiting for the selected goal, the AI ends its turn instead of buying unrelated roads or development cards. Required decisions, setup roads and free development-card roads keep their existing path. No goal means the previous road/development-card priorities still apply.

No surplus means no trade: with exactly one brick, sheep and wood, zero wheat and no other cards, the AI waits rather than exchanging away the settlement ingredients. With five wood, one brick and one sheep, it can trade four wood for wheat and retain the final wood needed to build. A matching 2:1 port requires only three wood to do the same.

## Board-aware opening

Opening decisions now use `OpeningScorer` in `opening.py`; later settlement, robber, trading, and spending logic is unchanged. The previous complete player is preserved in `pre_opening_player.py`.

1. Sum each resource's dice probabilities over all land hexes once. This is a board supply index, not an actual occupied production estimate. Tile count alone misses the importance of numbers. Ore/brick usually have three hexes (not three settlement nodes); 6 and 8 each have probability 5/36, while 5 and 9 each have 4/36.
2. Scarcity weight = average resource supply / that resource's supply, bounded to 0.75–1.75. Missing resources get the maximum weight but still contribute no production. Small explicit demand factors are wheat 1.2, ore 1.15, sheep 0.9, wood/brick 1.0. These are initial assumptions rather than fitted values.
3. Candidate production is weighted by scarcity and demand. Existing owned production reduces the marginal reward for more of the same resource: divide by `1 + existing_resource_production / (6/36)`. Each newly covered resource adds 3/36 (the selected tuned default; previously 2/36). The second pick therefore complements the first.
4. Port utility counts likely surplus above 4/36 expected production for a resource, divided by its port exchange rate, capped at 3/36. A 3:1 port uses aggregate surplus. A matching port at the candidate or already owned receives full value; a possible port two roads away receives 35%, three roads away 20%. Occupied/illegal port sites and routes blocked by enemy buildings/roads are excluded. A port one road away from the candidate violates the settlement distance rule and gets no expansion bonus. Only the best port bonus counts. Future access is speculative; this score does not reserve a port or guarantee affordable roads.
5. For the first pick, add 35% of the best complementary second-pick score among currently legal, nonadjacent sites. Opponents may take that site before the second placement. This is limited opening lookahead rather than a game-tree search.
6. Initial roads point toward productive available settlement/port targets, discounted by distance. Later road selection stays unchanged.

Inspect `OpeningScorer.supply`, `.scarcity`, and `.components(board, color, node)` to explain a rating; components separate weighted production, diversity, and ports. `evaluate_opening.py` saves board rarity, the actual two placements, initial production and resource coverage, and full-game outcomes. Initial probability-weighted production ignores robber blocking and has units expected cards per roll.

This score does not model opponents' future picks, correlations between dice numbers, second-settlement starting cards, or a full expansion plan. Opening strategy still has meaningful tradeoffs; a higher score is not proof of an optimal placement. Controlled tests cover scarcity versus tile count, 5-ore versus 8-sheep, resource complementarity, useful/weak ports, illegal nearby ports, and blocked routes.

```sh
.venv/bin/python -m unittest discover -s tests
PYTHONPATH=. .venv/bin/python experiments/archive/evaluate_opening.py --games 100 --seed 100
```

Opening diversity and repeat pressure are configurable through `OpeningWeights`. Current defaults are 3 pips and penalty 1. See `OPENING_TUNING_REPORT.md` for the completed experiments and their limitations.

## Settlement-directed road expansion

`expansion.road_scores` uses the engine's `STATIC_GRAPH`, `board.board_buildable_ids`, road ownership and public buildings. Enemy buildings and roads block expansion paths. Owned roads have cost zero, empty edges cost one. For each legal candidate road, treating that edge as owned must reduce the number of additional roads needed to reach a distance-rule-legal settlement site. Sites within three new roads of the existing network are considered. Score = the existing settlement score divided by `1 + roads still needed after this move`; the best improving target determines the road's score. Loops or dead ends without settlement access score zero. This calculation changes a private graph, not the engine game state or its random stream.

During a normal turn, a settlement goal continues reserving wood and brick. A city goal still tries trades first, then allows useful expansion with surplus wood/brick while preserving its ore/wheat requirements. This fixes the previous behavior where a city goal prevented expansion entirely. Optional roads with no expansion benefit are skipped, while forced free-road choices still return a legal road. Opening decisions and tuned opening weights are unchanged. Deliberate Longest Road pursuit and port-aware later expansion remain future work.

The old player is saved in `benchmarks/players/before_roads.py`. A 100-game comparison on seeds 0–99 with Python hash seed 0 against three ValueFunctionPlayers gave 15 → 24 wins and average VP 6.18 → 7.43. Total roads were similar (544 → 553, including initial and free roads), while total settlement build actions rose from 264 to 394 (including 200 setup placements per version). This supports more useful expansion in this sample, not a guaranteed win rate against all opponents. No exceptions or turn-limit games occurred. All 34 tests pass.
