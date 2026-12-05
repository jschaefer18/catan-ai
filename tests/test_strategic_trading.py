import unittest
from unittest.mock import patch

from catanatron import Game, Color
from catanatron.models.enums import Action, ActionType, ActionPrompt, RESOURCES
from catanatron.models.actions import generate_playable_actions
from catanatron.models.decks import SETTLEMENT_COST_FREQDECK, DEVELOPMENT_CARD_COST_FREQDECK
from catanatron.players.value import ValueFunctionPlayer, base_fn
from catan_ai_player import CatanAIPlayer
from benchmarks.players.trade_aware_value import TradeAwareValuePlayer
from trading import choose_response


class StrategicTradingTests(unittest.TestCase):
    def setUp(self):
        self.player = CatanAIPlayer(Color.RED)
        self.player.trading_policy = 'adaptive'
        self.game = Game([self.player] + [ValueFunctionPlayer(c) for c in
                        (Color.BLUE, Color.WHITE, Color.ORANGE)], seed=46)
        state = self.game.state
        while state.is_initial_build_phase:
            self.game.play_tick()
        state.current_player_index = state.current_turn_index = state.color_to_index[Color.RED]
        state.current_prompt = ActionPrompt.PLAY_TURN
        state.player_state[f'P{state.color_to_index[Color.RED]}_HAS_ROLLED'] = True
        for color in state.colors:
            self.hand(color, [0, 0, 0, 2, 1])
        self.hand(Color.RED, [5, 1, 1, 0, 0])
        state.resource_freqdeck = [14, 18, 18, 13, 16]

    def hand(self, color, hand):
        key = f'P{self.game.state.color_to_index[color]}'
        for r, count in zip(RESOURCES, hand):
            self.game.state.player_state[f'{key}_{r}_IN_HAND'] = count

    def bank(self):
        return Action(Color.RED, ActionType.MARITIME_TRADE, ('WOOD',)*4 + ('WHEAT',))

    def offer(self):
        self.hand(Color.RED, [0, 0, 2, 0, 0])
        offer = Action(Color.RED, ActionType.OFFER_TRADE, (0, 0, 2, 0, 0, 0, 0, 0, 1, 0))
        self.game.playable_actions = generate_playable_actions(self.game.state)
        self.game.execute(offer)
        return self.game.state.current_player(), self.game.playable_actions

    def test_original_value_rejects_beneficial_offer_because_scores_tie(self):
        actor, actions = self.offer()
        self.assertEqual({a.action_type for a in actions}, {ActionType.REJECT_TRADE, ActionType.ACCEPT_TRADE})
        values = []
        for action in actions:
            copy = self.game.copy()
            copy.execute(action)
            values.append(base_fn()(copy, actor.color))
        self.assertEqual(values[0], values[1])
        self.assertEqual(actor.decide(self.game, actions).action_type, ActionType.REJECT_TRADE)
        aware = TradeAwareValuePlayer(actor.color)
        self.assertEqual(aware.decide(self.game, actions).action_type, ActionType.ACCEPT_TRADE)

    def test_bank_only_never_offers(self):
        self.player.trading_policy = 'bank-only'
        self.assertEqual(self.player.choose_trade(self.game, [self.bank()], SETTLEMENT_COST_FREQDECK), self.bank())

    def test_generous_offers_two_then_three_without_spending_reserve(self):
        self.player.trading_policy = 'generous'
        with patch.object(self.game.state.board, 'get_player_port_resources', return_value=set()):
            first = self.player.choose_trade(self.game, [], SETTLEMENT_COST_FREQDECK)
            second = self.player.choose_trade(self.game, [], SETTLEMENT_COST_FREQDECK)
        self.assertEqual(sum(first.value[:5]), 2)
        self.assertEqual(sum(second.value[:5]), 3)

    def test_own_port_caps_offer_below_bank_price(self):
        self.player.trading_policy = 'generous'
        with patch.object(self.game.state.board, 'get_player_port_resources', return_value={'WOOD'}):
            action = self.player.choose_trade(self.game, [], SETTLEMENT_COST_FREQDECK)
        self.assertEqual(sum(action.value[:5]), 1)

    def test_no_opponent_supply_skips_offer(self):
        self.game.state.resource_freqdeck[3] = 19
        self.assertEqual(self.player.choose_trade(self.game, [self.bank()], SETTLEMENT_COST_FREQDECK), self.bank())

    def test_private_opponent_hands_do_not_change_offer(self):
        first = self.player.choose_trade(self.game, [], SETTLEMENT_COST_FREQDECK)
        self.player._offers.clear()
        for color in self.game.state.colors:
            if color != Color.RED:
                self.hand(color, [19, 0, 0, 0, 0])
        second = self.player.choose_trade(self.game, [], SETTLEMENT_COST_FREQDECK)
        self.assertEqual(first, second)

    def test_three_rejected_offers_trigger_pause_self_responses_excluded(self):
        state = self.game.state
        offer = Action(Color.RED, ActionType.OFFER_TRADE, (1, 0, 0, 0, 0, 0, 0, 0, 1, 0))
        state.current_trade = (*offer.value, state.color_to_index[Color.RED])
        for _ in range(3):
            self.player.step(self.game, offer)
            self.player.step(self.game, Action(Color.RED, ActionType.REJECT_TRADE, state.current_trade))
            for c in state.colors:
                if c != Color.RED:
                    self.player.step(self.game, Action(c, ActionType.REJECT_TRADE, state.current_trade))
        self.assertGreater(self.player._trade_pause_until, state.num_turns)
        self.assertEqual(self.player.choose_trade(self.game, [self.bank()], SETTLEMENT_COST_FREQDECK), self.bank())
        state.num_turns = self.player._trade_pause_until
        self.assertEqual(self.player.choose_trade(self.game, [], SETTLEMENT_COST_FREQDECK).action_type, ActionType.OFFER_TRADE)

    def test_accept_response_evaluates_transfer_before_confirmation(self):
        actor, actions = self.offer()
        self.assertEqual(choose_response(actor, self.game, actions, DEVELOPMENT_CARD_COST_FREQDECK).action_type,
                         ActionType.ACCEPT_TRADE)

    def test_last_opponent_acceptance_prevents_false_cooldown(self):
        state = self.game.state
        offer = Action(Color.RED, ActionType.OFFER_TRADE, (1, 0, 0, 0, 0, 0, 0, 0, 1, 0))
        state.current_trade = (*offer.value, state.color_to_index[Color.RED])
        self.player._rejected_offers = 2
        self.player.step(self.game, offer)
        self.player.step(self.game, Action(Color.RED, ActionType.REJECT_TRADE, state.current_trade))
        opponents = [c for c in state.colors if c != Color.RED]
        for color in opponents[:-1]:
            self.player.step(self.game, Action(color, ActionType.REJECT_TRADE, state.current_trade))
        self.player.step(self.game, Action(opponents[-1], ActionType.ACCEPT_TRADE, state.current_trade))
        self.assertEqual(self.player._rejected_offers, 0)
        self.assertEqual(self.player._trade_pause_until, -1)

    def test_reject_trade_that_spends_reserved_cards(self):
        actor, actions = self.offer()
        self.assertEqual(choose_response(actor, self.game, actions, [0, 0, 0, 2, 3]).action_type,
                         ActionType.REJECT_TRADE)

    def test_reject_helping_opponent_near_victory(self):
        actor, actions = self.offer()
        key = f'P{self.game.state.color_to_index[Color.RED]}'
        self.game.state.player_state[f'{key}_VICTORY_POINTS'] = 8
        self.assertEqual(choose_response(actor, self.game, actions, DEVELOPMENT_CARD_COST_FREQDECK).action_type,
                         ActionType.REJECT_TRADE)

    def test_confirmed_trade_moves_resources_correctly(self):
        actor, actions = self.offer()
        accepted_color = actor.color
        while self.game.state.current_prompt == ActionPrompt.DECIDE_TRADE:
            actions = self.game.playable_actions
            kind = ActionType.ACCEPT_TRADE if self.game.state.current_color() == accepted_color else ActionType.REJECT_TRADE
            self.game.execute(next(a for a in actions if a.action_type == kind))
        confirm = next(a for a in self.game.playable_actions if a.action_type == ActionType.CONFIRM_TRADE)
        self.game.execute(confirm)
        from catanatron.state_functions import get_player_freqdeck
        self.assertEqual(get_player_freqdeck(self.game.state, Color.RED), [0, 0, 0, 1, 0])
        self.assertEqual(get_player_freqdeck(self.game.state, accepted_color), [0, 0, 2, 1, 1])


if __name__ == '__main__':
    unittest.main()
