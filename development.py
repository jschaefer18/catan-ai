"""Development decisions using our hand and public board/bank information."""
from collections import Counter

from catanatron.models.actions import road_building_possibilities
from catanatron.models.decks import DEVELOPMENT_CARD_COST_FREQDECK
from catanatron.models.enums import ActionType, CITY, RESOURCES
from catanatron.state_functions import (
    get_dev_cards_in_hand, get_largest_army, get_played_dev_cards,
    get_player_freqdeck,
)
from expansion import road_scores


DEV_ACTIONS = {ActionType.PLAY_KNIGHT_CARD, ActionType.PLAY_MONOPOLY,
               ActionType.PLAY_YEAR_OF_PLENTY, ActionType.PLAY_ROAD_BUILDING}


def choose_development(player, game, actions):
    candidates = [a for a in actions if a.action_type in DEV_ACTIONS]
    if not candidates:
        return None
    state, color = game.state, player.color
    board = state.board
    before_roll = any(a.action_type == ActionType.ROLL for a in actions)
    hand = get_player_freqdeck(state, color)
    goal = (player.resource_goal(game) if hasattr(player, 'resource_goal')
            else player.build_goal(game))
    missing = [max(0, cost - have) for cost, have in zip(goal, hand)] if goal else [0]*5
    ranked = []
    for action in candidates:
        score = 0
        if action.action_type == ActionType.PLAY_KNIGHT_CARD:
            tile = board.map.land_tiles[board.robber_coordinate]
            blocked = sum(board.map.node_production[n].get(tile.resource, 0) *
                          (2 if kind == CITY else 1)
                          for n, (owner, kind) in board.buildings.items()
                          if owner == color and n in tile.nodes.values())
            army_owner, army_size = get_largest_army(state)
            played = get_played_dev_cards(state, color, 'KNIGHT')
            takes_army = army_owner != color and played + 1 >= max(3, (army_size or 0) + 1)
            # Free production before the roll, or take an available two-point bonus.
            if blocked > 0:
                score = 80 + blocked
            elif takes_army:
                score = 90
            elif not before_roll and army_owner != color:
                # Specialists can raise this modest progress reward when they
                # are willing to spend a Knight before it immediately takes
                # Largest Army. Preserve the historical default for others.
                score = getattr(player, 'knight_progress_score', 15)
        elif before_roll:
            continue  # Roll before taking resources that could be discarded on a seven.
        elif action.action_type == ActionType.PLAY_YEAR_OF_PLENTY:
            gain = Counter(action.value)
            progress = sum(min(missing[i], gain[r]) for i, r in enumerate(RESOURCES))
            if progress:
                finishes = progress == sum(missing)
                score = (60 if finishes else 20) + progress
        elif action.action_type == ActionType.PLAY_MONOPOLY:
            index = RESOURCES.index(action.value)
            # Standard bank has 19 of each. Only the aggregate outside our hand
            # is inferred; individual opponents' hidden resource types are unused.
            available = max(0, 19 - state.resource_freqdeck[index] - hand[index])
            progress = min(missing[index], available)
            finishes = bool(sum(missing)) and progress == sum(missing)
            if available >= player.monopoly_minimum or (finishes and available >= 2):
                score = (65 if finishes else 25) + available + progress
        elif action.action_type == ActionType.PLAY_ROAD_BUILDING:
            roads = road_building_possibilities(state, color, False)
            scores = (player.score_roads(game, roads, free=True) if hasattr(player, 'score_roads')
                      else road_scores(board, color, roads, lambda n: player.settlement_score(game, n)))
            if scores and max(scores.values()) > 0:
                score = 30 + max(scores.values())
        if score > 0:
            ranked.append((score, action))
    return max(ranked, key=lambda item: item[0])[1] if ranked else None


def choose_purchase(player, game, actions, goal):
    buy = next((a for a in actions if a.action_type == ActionType.BUY_DEVELOPMENT_CARD), None)
    if buy is None or player.development_purchase == 'original':
        return None
    state, color = game.state, player.color
    # Avoid stockpiling cards faster than the one-per-turn play limit.
    if get_dev_cards_in_hand(state, color) - get_dev_cards_in_hand(state, color, 'VICTORY_POINT') >= 2:
        return None
    hand = get_player_freqdeck(state, color)
    after = [h-c for h, c in zip(hand, DEVELOPMENT_CARD_COST_FREQDECK)]
    if goal is None:
        return buy
    preserves_goal = all(a >= min(h, c) for a, h, c in zip(after, hand, goal))
    if (not preserves_goal and hasattr(player, 'protect_purchase')
            and player.protect_purchase(game, goal)):
        return None
    if preserves_goal or player.development_purchase == 'eager':
        return buy
    if player.development_purchase == 'balanced':
        # Permit a detour only when the selected building is still distant.
        deficit = sum(max(0, c-h) for c, h in zip(goal, hand))
        if deficit >= 3:
            return buy
    return None
