"""Relieve production bottlenecks and protect concrete building plans."""
from collections import Counter

from catanatron.models.enums import CITY, RESOURCES
from catanatron.models.decks import CITY_COST_FREQDECK, SETTLEMENT_COST_FREQDECK
from catanatron.state_functions import get_player_freqdeck, get_actual_victory_points
from fallback_planning import fallback_plan


def bottleneck_bonus(board, color, node):
    income = Counter()
    for owned_node, (owner, kind) in board.buildings.items():
        if owner == color:
            for resource, amount in board.map.node_production[owned_node].items():
                income[resource] += 36 * amount * (2 if kind == CITY else 1)
    # Reward useful new supply up to four pips, tapering away once our current
    # supply reaches three pips. A tiny new source cannot earn the full bonus.
    return sum(2 * min(4, 36 * amount) * max(0, 3-income[r]) / 3
               for r, amount in board.map.node_production[node].items())


def expansion_plan(player, game, building_goal):
    if not player.strategic_planning or building_goal != CITY_COST_FREQDECK:
        return None
    state = game.state
    hand = get_player_freqdeck(state, player.color)
    city_missing = sum(max(0, c-h) for c, h in zip(building_goal, hand))
    if (city_missing == 0 or state.board.buildable_node_ids(player.color)
            or get_actual_victory_points(state, player.color) >= game.vps_to_win-2):
        return None
    route = fallback_plan(player, game, site_filter=lambda node:
                          bottleneck_bonus(state.board, player.color, node) >= 4)
    if route is None or route.kind != 'expand_to_settlement' or route.roads_needed > 3:
        return None
    benefit = bottleneck_bonus(state.board, player.color, route.target)
    missing = sum(max(0, c-h) for c, h in zip(route.cost, hand))
    # A bounded alternative to the city: fix a real shortage, within three roads,
    # without choosing a plan substantially farther from our current hand.
    return route if benefit >= 4 and missing <= city_missing + 2 else None


def protect_purchase(player, game, goal):
    if not player.strategic_planning or goal is None:
        return False
    hand = get_player_freqdeck(game.state, player.color)
    missing = sum(max(0, c-h) for c, h in zip(goal, hand))
    if missing > 2:
        return False
    committed = getattr(player, '_building_trade', None)
    if committed == (game.state.num_turns, tuple(goal)):
        return True
    if list(goal) == SETTLEMENT_COST_FREQDECK:
        if missing <= 1:
            return True
        return any(bottleneck_bonus(game.state.board, player.color, node) >= 4
                   for node in game.state.board.buildable_node_ids(player.color))
    route = expansion_plan(player, game, player.build_goal(game))
    return route is not None and tuple(goal) == route.cost
