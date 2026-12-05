"""Choose reachable building goals from our hand and public production."""
from collections import Counter
from dataclasses import dataclass

from catanatron.models.decks import CITY_COST_FREQDECK, SETTLEMENT_COST_FREQDECK
from catanatron.models.enums import CITY, SETTLEMENT, RESOURCES
from catanatron.state_functions import get_actual_victory_points, get_player_freqdeck

COSTS = {SETTLEMENT: SETTLEMENT_COST_FREQDECK, CITY: CITY_COST_FREQDECK}


@dataclass(frozen=True)
class BuildingGoal:
    kind: str
    node: int
    missing: int
    production_pips: float
    score: float


def available_targets(player, game):
    state = game.state
    buildings = state.buildings_by_color[player.color]
    targets = {}
    if len(buildings[SETTLEMENT]) < 5:
        nodes = sorted(state.board.buildable_node_ids(player.color))
        if nodes:
            targets[SETTLEMENT] = nodes
    if buildings[SETTLEMENT] and len(buildings[CITY]) < 4:
        targets[CITY] = sorted(buildings[SETTLEMENT])
    return targets


def rank_goals(player, game, targets=None):
    """Rank sites by marginal production and distance from paying their cost.

    Both buildings add one VP. Cities add one copy of a site's production,
    not two: the existing settlement already produces the first copy.
    """
    targets = available_targets(player, game) if targets is None else targets
    if not targets:
        return []
    state, board = game.state, game.state.board
    hand = get_player_freqdeck(state, player.color)
    income = Counter()
    for node, (owner, kind) in board.buildings.items():
        if owner == player.color:
            for resource, amount in board.map.node_production[node].items():
                income[resource] += 36 * amount * (2 if kind == CITY else 1)
    # Prefer quick points over investment when close to winning. Only read our VP.
    points = get_actual_victory_points(state, player.color)
    point_value = 36 if points >= game.vps_to_win - 2 else 12
    ranked = []
    for kind, nodes in targets.items():
        shortages = [max(0, c-h) for c, h in zip(COSTS[kind], hand)]
        missing = sum(shortages)
        for node in nodes:
            production = board.map.node_production[node]
            pips = 36 * sum(production.values())
            diversity = sum(amount > 0 and income[r] == 0 for r, amount in production.items()) if kind == SETTLEMENT else 0
            benefit = point_value + pips + diversity
            if player.goal_policy == 'expansion' and kind == SETTLEMENT:
                benefit *= 1.5  # Retain expansion access and diversify production.
            if player.goal_policy == 'conservative':
                score = -missing + (2 if kind == SETTLEMENT else 0)
            elif player.goal_policy == 'closest':
                score = -missing
            elif player.goal_policy == 'income':
                # A bounded relative delay estimate, not a forecast of turns.
                delay = sum(n / (1 + income[r]) for r, n in zip(RESOURCES, shortages))
                score = benefit / (1 + 3 * delay)
            elif player.goal_policy == 'city_army':
                # Preserve early settlement expansion; later, invest in strong
                # city sites that compound the army/development economy.
                city_bias = getattr(player, 'city_goal_multiplier', 1.5)
                owned_settlements = len(state.buildings_by_color[player.color][SETTLEMENT])
                min_settlements = getattr(player, 'city_min_settlements', 3)
                min_city_pips = getattr(player, 'city_min_production_pips', 5)
                if (kind == CITY and (owned_settlements >= min_settlements
                        or len(targets.get(SETTLEMENT, ())) == 0)
                        and pips >= min_city_pips):
                    benefit *= city_bias
                score = benefit / (1 + missing)
            else:
                score = benefit / (1 + missing)
            ranked.append(BuildingGoal(kind, node, missing, pips, score))
    # A funded building always outranks an unfunded one; ties remain stable.
    return sorted(ranked, key=lambda g: (g.missing == 0, g.score,
                  g.production_pips, g.kind == SETTLEMENT, -g.node), reverse=True)


def choose_goal_cost(player, game):
    targets = available_targets(player, game)
    if not targets:
        return None
    if len(targets) == 1:
        return COSTS[next(iter(targets))]
    return COSTS[rank_goals(player, game, targets)[0].kind]


def close_to_goal(player, game, goal):
    """Optional experiment: protect a building that is just one card short."""
    if not player.protect_close_goal or goal is None:
        return False
    hand = get_player_freqdeck(game.state, player.color)
    return sum(max(0, c-h) for c, h in zip(goal, hand)) <= 1
