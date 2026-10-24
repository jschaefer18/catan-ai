"""Discard one legal card while preserving the current building goal."""
from collections import Counter

from catanatron.models.enums import ActionType, CITY, RESOURCES
from catanatron.state_functions import get_player_freqdeck


def choose_discard(player, game, actions):
    candidates = [a for a in actions if a.action_type == ActionType.DISCARD_RESOURCE]
    if not candidates:
        return None

    # The engine asks for one card at a time, including outside our turn.
    # Recompute from the remaining hand; never cache a goal across discards.
    hand = get_player_freqdeck(game.state, player.color)
    goal = (player.resource_goal(game) if hasattr(player, 'resource_goal')
            else player.build_goal(game))
    reserve = goal if goal is not None else [0] * len(RESOURCES)
    income = Counter()
    board = game.state.board
    for node, (owner, kind) in board.buildings.items():
        if owner == player.color:
            for resource, amount in board.map.node_production[node].items():
                income[resource] += amount * (2 if kind == CITY else 1)

    def score(action):
        index = RESOURCES.index(action.value)
        surplus = hand[index] - reserve[index]
        # Never break a reservation while any legal surplus card remains.
        # Shed the largest surplus first; if forced to spend reserved cards,
        # prefer resources we produce more readily, then larger holdings.
        return (surplus > 0, max(surplus, 0), income[action.value],
                hand[index], -index)

    return max(candidates, key=score)
