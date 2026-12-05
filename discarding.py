"""Discard one legal card while preserving the current building goal."""
from collections import Counter

from catanatron.models.enums import ActionType, CITY, RESOURCES
from catanatron.state_functions import get_player_freqdeck


def trade_bundle(player, game, hand, goal, income):
    """Reserve a goal plus one bank exchange that fits after all discards."""
    if goal is None:
        return None
    state = game.state
    remaining = state.discard_counts[state.color_to_index[player.color]]
    keep = sum(hand) - remaining
    if remaining <= 0 or sum(goal) > keep or all(h >= c for h, c in zip(hand, goal)):
        return None
    ports = state.board.get_player_port_resources(player.color)
    candidates = []
    for receive, resource in enumerate(RESOURCES):
        if hand[receive] >= goal[receive] or state.resource_freqdeck[receive] <= 0:
            continue
        for give, offered in enumerate(RESOURCES):
            if give == receive:
                continue
            rate = 2 if offered in ports else (3 if None in ports else 4)
            reserve = list(goal)
            reserve[receive] -= 1
            reserve[give] += rate
            if sum(reserve) <= keep and all(h >= c for h, c in zip(hand, reserve)):
                rank = (-sum(reserve), income[offered], hand[give], -give, -receive)
                candidates.append((rank, dict(reserve=reserve, give=offered,
                                              receive=resource, rate=rate)))
    return max(candidates, key=lambda item: item[0])[1] if candidates else None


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

    if getattr(player, 'trade_aware_discards', False):
        bundle = trade_bundle(player, game, hand, goal, income)
        player._last_discard_bundle = bundle
        if bundle is not None:
            reserve = bundle['reserve']

    def score(action):
        index = RESOURCES.index(action.value)
        surplus = hand[index] - reserve[index]
        # Never break a reservation while any legal surplus card remains.
        # Shed the largest surplus first; if forced to spend reserved cards,
        # prefer resources we produce more readily, then larger holdings.
        return (surplus > 0, max(surplus, 0), income[action.value],
                hand[index], -index)

    return max(candidates, key=score)
