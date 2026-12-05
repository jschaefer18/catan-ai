import unittest
from types import SimpleNamespace
from catanatron import Color
from catanatron.models.enums import Action, ActionType, RESOURCES, WOOD, WHEAT, ORE
from catan_ai_player import CatanAIPlayer
from catanatron.models.decks import SETTLEMENT_COST_FREQDECK


class TradingTests(unittest.TestCase):
    def setUp(self):
        self.player = CatanAIPlayer(Color.RED)
        self.player.trading_policy = 'legacy'

    def game(self, hand):
        return SimpleNamespace(id='test', state=SimpleNamespace(num_turns=1,
            color_to_index={Color.RED: 0},
            player_state={f'P0_{r}_IN_HAND': n for r, n in zip(RESOURCES, hand)}))

    def bank(self, give, receive, rate=4):
        return Action(Color.RED, ActionType.MARITIME_TRADE,
                      tuple([give]*rate + [None]*(4-rate) + [receive]))

    def test_offer_only_surplus_for_missing_wheat(self):
        game = self.game([2, 1, 1, 0, 0])
        action = self.player.choose_trade(game, [], SETTLEMENT_COST_FREQDECK)
        self.assertEqual(action.action_type, ActionType.OFFER_TRADE)
        self.assertEqual(action.value, (1, 0, 0, 0, 0, 0, 0, 0, 1, 0))

    def test_two_offers_then_bank_preserves_settlement(self):
        game = self.game([5, 1, 1, 0, 0])
        bank = self.bank(WOOD, WHEAT)
        first = self.player.choose_trade(game, [bank], SETTLEMENT_COST_FREQDECK)
        second = self.player.choose_trade(game, [bank], SETTLEMENT_COST_FREQDECK)
        self.assertNotEqual(first.value, second.value)
        self.assertEqual(sum(second.value[:5]), 2)
        self.assertEqual(self.player.choose_trade(game, [bank], SETTLEMENT_COST_FREQDECK), bank)

    def test_never_trade_reserved_wood(self):
        game = self.game([4, 1, 1, 0, 0])
        self.player._trade_turn = ('test', 1)
        self.player._offers = {1, 2}
        self.assertIsNone(self.player.choose_trade(game, [self.bank(WOOD, WHEAT)], SETTLEMENT_COST_FREQDECK))

    def test_port_trade_and_ignore_unneeded_resource(self):
        game = self.game([3, 1, 1, 0, 0])
        self.player._trade_turn = ('test', 1)
        self.player._offers = {1, 2}
        wheat, ore = self.bank(WOOD, WHEAT, 2), self.bank(WOOD, ORE, 2)
        self.assertEqual(self.player.choose_trade(game, [ore, wheat], SETTLEMENT_COST_FREQDECK), wheat)

    def test_no_offer_without_surplus_or_when_goal_complete(self):
        self.assertIsNone(self.player.choose_trade(self.game([1, 1, 1, 0, 0]), [], SETTLEMENT_COST_FREQDECK))
        self.assertIsNone(self.player.choose_trade(self.game([5, 1, 1, 1, 0]), [], SETTLEMENT_COST_FREQDECK))

    def test_offer_budget_resets_next_turn(self):
        game = self.game([3, 1, 1, 0, 0])
        self.player.choose_trade(game, [], SETTLEMENT_COST_FREQDECK)
        self.player.choose_trade(game, [], SETTLEMENT_COST_FREQDECK)
        self.assertIsNone(self.player.choose_trade(game, [], SETTLEMENT_COST_FREQDECK))
        game.state.num_turns += 1
        self.assertEqual(self.player.choose_trade(game, [], SETTLEMENT_COST_FREQDECK).action_type, ActionType.OFFER_TRADE)


if __name__ == '__main__':
    unittest.main()
