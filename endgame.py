"""Find a guaranteed winning build after at most two bank/port trades."""
from collections import deque
from dataclasses import dataclass

from catanatron.models.enums import ActionType
from catanatron.state_functions import get_actual_victory_points, get_player_freqdeck


@dataclass(frozen=True)
class WinningPlan:
    actions: tuple


def winning_build_plan(player, game, actions):
    if not any(a.action_type == ActionType.END_TURN for a in actions):
        return None  # Only our normal post-roll turn, never forced decisions.
    if get_actual_victory_points(game.state, player.color) < game.vps_to_win-1:
        return None

    queue = deque([(game, (), actions)])
    seen = {tuple(get_player_freqdeck(game.state, player.color))}
    while queue:
        current, path, legal = queue.popleft()
        # Breadth-first order prefers an immediate win to any trading sequence.
        for action in sorted(legal, key=lambda a: (a.action_type.name, repr(a.value))):
            if action.action_type not in (ActionType.BUILD_SETTLEMENT, ActionType.BUILD_CITY):
                continue
            future = current.copy()
            future.execute(action)
            if future.winning_color() == player.color:
                return WinningPlan(path + (action,))
        if len(path) == 2:
            continue
        for action in sorted(legal, key=lambda a: repr(a.value)):
            if action.action_type != ActionType.MARITIME_TRADE:
                continue
            future = current.copy()
            future.execute(action)
            hand = tuple(get_player_freqdeck(future.state, player.color))
            if hand in seen:
                continue
            seen.add(hand)
            queue.append((future, path + (action,), future.playable_actions))
    return None
