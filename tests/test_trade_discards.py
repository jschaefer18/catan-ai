import unittest
from unittest.mock import patch
from collections import Counter

from catanatron import Color, Game, RandomPlayer
from catanatron.models.actions import generate_playable_actions
from catanatron.models.enums import ActionPrompt, ActionType, RESOURCES, CITY, SETTLEMENT
from catanatron.models.decks import SETTLEMENT_COST_FREQDECK
from catanatron.state_functions import get_player_freqdeck
from catan_ai_player import CatanAIPlayer
from discarding import trade_bundle


class TradeDiscardTests(unittest.TestCase):
    def setUp(self):
        self.player = CatanAIPlayer(Color.RED)
        self.game = Game([self.player, RandomPlayer(Color.BLUE)], seed=42)
        self.state = self.game.state
        board = self.state.board
        board.build_settlement(Color.RED, 0, initial_build_phase=True)
        board.build_city(Color.RED, 0)
        board.build_road(Color.RED, (0, 1))
        board.build_road(Color.RED, (1, 2))
        self.state.buildings_by_color[Color.RED][CITY] = [0]
        self.key = f'P{self.state.color_to_index[Color.RED]}'
        self.state.player_state[f'{self.key}_ACTUAL_VICTORY_POINTS'] = 8
        self.state.is_initial_build_phase = False
        self.state.current_player_index = self.state.color_to_index[Color.RED]
        self.state.current_turn_index = self.state.color_to_index[Color.BLUE]
        self.state.current_prompt = ActionPrompt.DISCARD
        self.state.is_discarding = True
        self.hand([0, 3, 6, 5, 0], 7)

    def hand(self, values, remaining):
        for r, n in zip(RESOURCES, values):
            self.state.player_state[f'{self.key}_{r}_IN_HAND'] = n
        self.state.resource_freqdeck = [19-n for n in values]
        self.state.discard_counts[self.state.color_to_index[Color.RED]] = remaining
        self.game.playable_actions = generate_playable_actions(self.state)

    def discard_all(self):
        while self.state.is_discarding:
            action = self.player.decide(self.game, self.game.playable_actions)
            self.assertIn(action, self.game.playable_actions)
            self.game.execute(action)
        return get_player_freqdeck(self.state, Color.RED)

    def test_logged_hand_retains_trade_then_settlement_bundle(self):
        self.assertEqual(self.discard_all(), [0, 1, 5, 1, 0])
        self.state.current_player_index = self.state.current_turn_index = self.state.color_to_index[Color.RED]
        self.state.current_prompt = ActionPrompt.PLAY_TURN
        self.state.is_moving_knight = False
        self.state.player_state[f'{self.key}_HAS_ROLLED'] = True
        self.game.playable_actions = generate_playable_actions(self.state)
        self.player._trade_turn = (self.game.id, self.state.num_turns)
        self.player._offers = {1, 2}
        trade = self.player.decide(self.game, self.game.playable_actions)
        self.assertEqual(trade.action_type, ActionType.MARITIME_TRADE)
        self.assertEqual(trade.value, ('SHEEP',)*4 + ('WOOD',))
        self.game.execute(trade)
        build = self.player.decide(self.game, self.game.playable_actions)
        self.assertEqual(build.action_type, ActionType.BUILD_SETTLEMENT)
        self.game.execute(build)

    def test_existing_two_to_one_port_uses_smaller_bundle(self):
        self.hand([0, 3, 3, 3, 1], 5)
        with patch.object(self.state.board, 'get_player_port_resources', return_value={'SHEEP'}):
            bundle = trade_bundle(self.player, self.game, get_player_freqdeck(self.state, Color.RED),
                                  SETTLEMENT_COST_FREQDECK, Counter())
        self.assertEqual(bundle['rate'], 2)
        self.assertEqual(bundle['reserve'], [0, 1, 3, 1, 0])

    def test_no_impossible_bundle_or_unavailable_bank_resource(self):
        hand = get_player_freqdeck(self.state, Color.RED)
        self.state.resource_freqdeck[0] = 0
        self.assertIsNone(trade_bundle(self.player, self.game, hand, SETTLEMENT_COST_FREQDECK, Counter()))
        self.state.resource_freqdeck[0] = 19
        self.state.discard_counts[self.state.color_to_index[Color.RED]] = 8
        self.assertIsNone(trade_bundle(self.player, self.game, hand, SETTLEMENT_COST_FREQDECK, Counter()))

    def test_funded_building_is_preserved_without_unnecessary_exchange(self):
        self.hand([1, 1, 1, 1, 4], 4)
        self.assertEqual(self.discard_all(), SETTLEMENT_COST_FREQDECK)

    def test_multiple_missing_resources_fall_back_to_existing_policy(self):
        self.hand([0, 3, 6, 0, 0], 4)
        self.assertIsNone(trade_bundle(self.player, self.game, get_player_freqdeck(self.state, Color.RED),
                                      SETTLEMENT_COST_FREQDECK, Counter()))
        self.assertEqual(sum(self.discard_all()), 5)

    def test_no_goal_has_no_trade_bundle(self):
        self.assertIsNone(trade_bundle(self.player, self.game, get_player_freqdeck(self.state, Color.RED),
                                      None, Counter()))


if __name__ == '__main__':
    unittest.main()
