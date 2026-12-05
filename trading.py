"""Goal-preserving trades, using our hand and public opponent information."""
from collections import Counter

from catanatron.models.enums import Action, ActionType, RESOURCES, CITY
from catanatron.state_functions import get_player_freqdeck, get_visible_victory_points


def shortage(hand, goal):
    return sum(max(0, cost-have) for cost, have in zip(goal, hand))


def choose_bank_trade(hand, goal, actions):
    ranked = []
    for action in actions:
        if action.action_type != ActionType.MARITIME_TRADE:
            continue
        after = hand.copy()
        for resource in action.value[:4]:
            if resource is not None:
                after[RESOURCES.index(resource)] -= 1
        after[RESOURCES.index(action.value[4])] += 1
        if any(a < min(h, c) for a, h, c in zip(after, hand, goal)):
            continue
        deficit = shortage(after, goal)
        if deficit < shortage(hand, goal):
            ranked.append((deficit, -sum(after), action))
    return min(ranked, key=lambda item: item[:2])[-1] if ranked else None


def observe_trade(player, game, action):
    """Learn only from public responses to our offers, without inspecting hands."""
    if action.action_type == ActionType.OFFER_TRADE and action.color == player.color:
        player._pending_trade = [set(), False]
    elif action.action_type in (ActionType.ACCEPT_TRADE, ActionType.REJECT_TRADE):
        pending = getattr(player, '_pending_trade', None)
        if (pending is None or action.color == player.color or
                game.state.colors[game.state.current_trade[-1]] != player.color):
            return
        pending[0].add(action.color)
        pending[1] |= action.action_type == ActionType.ACCEPT_TRADE
        if len(pending[0]) == len(game.state.colors)-1:
            player._rejected_offers = 0 if pending[1] else player._rejected_offers + 1
            if player._rejected_offers >= 3:
                player._trade_pause_until = game.state.num_turns + 2 * len(game.state.colors)
                player._rejected_offers = 0
            player._pending_trade = None


def choose_trade(player, game, actions, goal):
    state = game.state
    hand = get_player_freqdeck(state, player.color)
    total_shortage = shortage(hand, goal)
    if not total_shortage:
        return None
    bank = choose_bank_trade(hand, goal, actions)
    if player.trading_policy == 'bank-only':
        return bank
    # Player offers are noisy and may be rejected. Save them for a build that
    # is actually close; guaranteed bank/port trades can still help earlier.
    if total_shortage > getattr(player, "max_trade_shortage", 2):
        return bank
    turn = (game.id, state.num_turns)
    if player._trade_turn != turn:
        player._trade_turn, player._offers = turn, set()
    # Web games reconstruct Player instances for each request, so the in-memory
    # offer set from before the last response may be gone. Rebuild this turn's
    # offers from the action log to avoid repeating rejected proposals forever.
    player._offers.update(_offers_this_turn(game, player.color))
    offer_limit = getattr(player, "max_trade_offers", 2)
    if len(player._offers) >= offer_limit:
        return bank
    if player.trading_policy == 'adaptive' and state.num_turns < player._trade_pause_until:
        return bank
    ports = state.board.get_player_port_resources(player.color)
    rates = {r: 2 if r in ports else (3 if None in ports else 4) for r in RESOURCES}
    income = {c: Counter() for c in state.colors}
    if player.trading_policy == 'adaptive':
        for node, (owner, kind) in state.board.buildings.items():
            for resource, amount in state.board.map.node_production[node].items():
                income[owner][resource] += 36 * amount * (2 if kind == CITY else 1)
    candidates = []
    for receive, resource in enumerate(RESOURCES):
        if hand[receive] >= goal[receive]:
            continue
        # Standard resource bank size is public. No specific opponent hand read.
        if 19 - state.resource_freqdeck[receive] - hand[receive] <= 0:
            continue
        for give, offered_resource in enumerate(RESOURCES):
            if give == receive:
                continue
            max_amount = min(hand[give] - goal[give], rates[offered_resource]-1)
            amounts = (2, 3, 1) if player.trading_policy == 'generous' else (1, 2)
            partner_value = max((income[c][resource] / (1 + income[c][offered_resource])
                                 for c in state.colors if c != player.color and
                                 get_visible_victory_points(state, c) < game.vps_to_win-2), default=0)
            for preference, amount in enumerate(amounts):
                if amount > max_amount:
                    continue
                offering, asking = [0]*5, [0]*5
                offering[give], asking[receive] = amount, 1
                value = tuple(offering+asking)
                if value in player._offers:
                    continue
                score = (goal[receive]-hand[receive], partner_value, -preference,
                         hand[give]-goal[give], -give, -receive)
                candidates.append((score, value))
    if candidates:
        value = max(candidates)[1]
        player._offers.add(value)
        return Action(player.color, ActionType.OFFER_TRADE, value)
    return bank


def _offers_this_turn(game, color):
    offers = set()
    for record in reversed(game.state.action_records):
        action = record.action
        if action.color == color and action.action_type == ActionType.END_TURN:
            break
        if action.color == color and action.action_type == ActionType.OFFER_TRADE:
            offers.add(tuple(action.value))
    return offers


def choose_response(player, game, actions, goal):
    reject = next((a for a in actions if a.action_type == ActionType.REJECT_TRADE), None)
    if reject is None:
        return None
    accept = next((a for a in actions if a.action_type == ActionType.ACCEPT_TRADE), None)
    if accept is None or goal is None:
        return reject
    proposer = game.state.colors[game.state.current_trade[-1]]
    if proposer == player.color or get_visible_victory_points(game.state, proposer) >= game.vps_to_win-2:
        return reject
    hand = get_player_freqdeck(game.state, player.color)
    received, paid = accept.value[:5], accept.value[5:10]
    after = [h+r-p for h, r, p in zip(hand, received, paid)]
    preserves = all(a >= min(h, c) for a, h, c in zip(after, hand, goal))
    # A real goal improvement, without surrendering reserved ingredients.
    return accept if preserves and shortage(after, goal) < shortage(hand, goal) else reject
