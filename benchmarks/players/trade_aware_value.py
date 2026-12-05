"""Benchmark-only ValueFunctionPlayer with explicit trade-response evaluation.

Normal actions retain the upstream value policy. Accept/reject compares the
proposed transfer against the responder's own feasible goal. This is a distinct
opponent, never a silent change to the original benchmark or engine.
"""
from catanatron.players.value import ValueFunctionPlayer
from catanatron.models.decks import SETTLEMENT_COST_FREQDECK, CITY_COST_FREQDECK, DEVELOPMENT_CARD_COST_FREQDECK
from catanatron.models.enums import ActionType, SETTLEMENT, CITY
from catanatron.state_functions import get_player_freqdeck
from trading import choose_response, shortage


class TradeAwareValuePlayer(ValueFunctionPlayer):
    def decide(self, game, actions):
        if any(a.action_type == ActionType.REJECT_TRADE for a in actions):
            state = game.state
            buildings = state.buildings_by_color[self.color]
            costs = []
            if len(buildings[SETTLEMENT]) < 5 and state.board.buildable_node_ids(self.color):
                costs.append(SETTLEMENT_COST_FREQDECK)
            if buildings[SETTLEMENT] and len(buildings[CITY]) < 4:
                costs.append(CITY_COST_FREQDECK)
            if state.development_listdeck:
                costs.append(DEVELOPMENT_CARD_COST_FREQDECK)
            hand = get_player_freqdeck(state, self.color)
            goal = min(costs, key=lambda c: shortage(hand, c)) if costs else None
            return choose_response(self, game, actions, goal)
        return super().decide(game, actions)
