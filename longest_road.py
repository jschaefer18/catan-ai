"""Bounded road planning using the engine's legal placements and award rules."""
from collections import Counter
from dataclasses import dataclass

from catanatron.models.enums import CITY, WOOD, BRICK, RESOURCES
from catanatron.state_functions import get_player_freqdeck, get_actual_victory_points


@dataclass(frozen=True)
class RoadPlan:
    length: int
    steps: int
    takes_award: bool


def road_income(board, color):
    """Nominal production in dice pips; require both road ingredients."""
    income = Counter()
    for node, (owner, kind) in board.buildings.items():
        if owner == color:
            for resource, amount in board.map.node_production[node].items():
                income[resource] += 36 * amount * (2 if kind == CITY else 1)
    return min(income[WOOD], income[BRICK])


def race_target(board, color):
    rival = max((n for c, n in board.road_lengths.items() if c != color), default=0)
    if board.road_color == color:
        # Defend only against a rival within one road, never stockpile a lead.
        own = board.road_lengths[color]
        return own + 1 if rival >= own - 1 else None
    return max(5, rival + 1)


def road_plans(board, color, actions, depth):
    """Best length after each first action and at most one additional road.

    Board.copy/build_road maintain components, blocked intersections, cycles,
    and award ownership just as in the real game. No live game is modified.
    """
    plans = {}
    for action in actions:
        after = board.copy()
        after.build_road(color, action.value)
        best = RoadPlan(after.road_lengths[color], 1, after.road_color == color)
        if depth >= 2 and not best.takes_award:
            for edge in sorted(after.buildable_edges(color)):
                future = after.copy()
                future.build_road(color, edge)
                candidate = RoadPlan(future.road_lengths[color], 2, future.road_color == color)
                if (candidate.takes_award, candidate.length, -candidate.steps) > (
                        best.takes_award, best.length, -best.steps):
                    best = candidate
        plans[action] = best
    return plans


def road_context(player, game, actions, free=False):
    if not actions:
        return None
    board, color = game.state.board, player.color
    own = getattr(board, 'road_lengths', {}).get(color, 0)
    if own < 2:
        return None
    target = race_target(board, color)
    gap = getattr(player, 'road_race_gap', 2)
    if target is None:
        return None
    total_roads = sum(owner == color for owner in board.roads.values()) // 2
    # A connecting road can join separate segments and gain several length units.
    if target - own > gap and not (total_roads > own and total_roads + 2 >= target):
        return None
    # Free roads need no recurring income; paid pursuit needs both resources.
    winning = (board.road_color != color and
               get_actual_victory_points(game.state, color) + 2 >= game.vps_to_win)
    minimum_income = getattr(player, 'road_race_min_income', 3)
    if not free and not winning and road_income(board, color) < minimum_income:
        return None
    key = f'P{game.state.color_to_index[color]}'
    pieces = game.state.player_state[f'{key}_ROADS_AVAILABLE']
    if pieces < 1:
        return None
    budget = min(2, pieces)
    if free and getattr(game.state, 'is_road_building', False):
        budget = min(budget, game.state.free_roads_available)
    if not free:
        hand = get_player_freqdeck(game.state, color)
        budget = min(budget, hand[RESOURCES.index(WOOD)], hand[RESOURCES.index(BRICK)])
    if budget < 1:
        return None
    return own, target, road_plans(board, color, actions, budget)


def score_roads(player, game, actions, expansion_scores, free=False):
    scores = expansion_scores.copy()
    context = road_context(player, game, actions, free)
    if context is None:
        return scores
    own, target, plans = context
    for action, plan in plans.items():
        gain = max(0, plan.length - own)
        # Settlement value remains relevant; prioritize a reachable free award.
        scores[action] += 0.08 * gain / plan.steps
        if free and game.state.board.road_color != player.color and plan.takes_award:
            scores[action] += 2 / plan.steps
    return scores


def choose_race_road(player, game, actions, goal, expansion_scores):
    context = road_context(player, game, actions)
    if context is None:
        return None
    own, target, plans = context
    hand = get_player_freqdeck(game.state, player.color)
    reserve = goal if goal is not None else [0] * len(RESOURCES)
    surplus = min(hand[i] - reserve[i] for i in (RESOURCES.index(WOOD), RESOURCES.index(BRICK)))
    candidates = []
    for action, plan in plans.items():
        if plan.length <= own:
            continue
        captures = game.state.board.road_color != player.color and plan.takes_award
        # A fully affordable capture may spend building reservations. Otherwise
        # use only surplus and do not divert wood/brick from a settlement.
        minimum_income = getattr(player, 'road_race_min_income', 3)
        if not captures and (surplus < plan.steps or
                             road_income(game.state.board, player.color) < minimum_income):
            continue
        if game.state.board.road_color == player.color and plan.length < target:
            continue
        candidates.append((captures, -plan.steps, plan.length,
                           expansion_scores[action], action))
    return max(candidates, key=lambda item: item[:-1])[-1] if candidates else None
