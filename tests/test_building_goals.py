import unittest
from collections import Counter
from types import SimpleNamespace
from unittest.mock import patch

from catanatron import Color
from catanatron.models.enums import Action, ActionType, RESOURCES, SETTLEMENT, CITY, ORE, WHEAT, WOOD
from catanatron.models.decks import SETTLEMENT_COST_FREQDECK, CITY_COST_FREQDECK
from catan_ai_player import CatanAIPlayer
from building_goals import rank_goals, close_to_goal


class BuildingGoalTests(unittest.TestCase):
    def setUp(self):
        self.player = CatanAIPlayer(Color.RED)
        self.player.goal_policy = 'productive'
        self.player.protect_close_goal = False
        self.board = SimpleNamespace(
            buildings={0: (Color.RED, SETTLEMENT)},
            map=SimpleNamespace(node_production={
                0: Counter({ORE: 8/36, WHEAT: 4/36}),
                1: Counter({WOOD: 3/36})}),
            buildable_node_ids=lambda color: [1])
        self.state = SimpleNamespace(board=self.board, is_initial_build_phase=False,
            buildings_by_color={Color.RED: {SETTLEMENT: [0], CITY: []}},
            color_to_index={Color.RED: 0}, player_state={'P0_ACTUAL_VICTORY_POINTS': 2})
        self.game = SimpleNamespace(state=self.state, vps_to_win=10)
        self.hand([0, 0, 0, 0, 0])

    def hand(self, hand):
        self.state.player_state.update({f'P0_{r}_IN_HAND': n for r, n in zip(RESOURCES, hand)})

    def action(self, kind, value=None):
        return Action(Color.RED, kind, value)

    def test_nearly_affordable_city_beats_distant_settlement(self):
        self.hand([0, 0, 0, 2, 2])
        self.assertEqual(self.player.build_goal(self.game), CITY_COST_FREQDECK)

    def test_nearly_affordable_settlement_beats_distant_city(self):
        self.hand([1, 1, 1, 0, 0])
        self.assertEqual(self.player.build_goal(self.game), SETTLEMENT_COST_FREQDECK)

    def test_strong_city_beats_weak_settlement_when_both_funded(self):
        self.hand([1, 1, 1, 2, 3])
        city = self.action(ActionType.BUILD_CITY, 0)
        settlement = self.action(ActionType.BUILD_SETTLEMENT, 1)
        self.assertEqual(self.player.decide(self.game,
                         [self.action(ActionType.END_TURN), settlement, city]), city)

    def test_funded_settlement_beats_unfunded_strong_city(self):
        self.hand([1, 1, 1, 1, 0])
        self.assertEqual(self.player.build_goal(self.game), SETTLEMENT_COST_FREQDECK)

    def test_city_counts_only_incremental_production(self):
        self.hand([1, 1, 1, 2, 3])
        self.board.map.node_production[1] = Counter({WOOD: 15/36})
        self.assertEqual(self.player.build_goal(self.game), SETTLEMENT_COST_FREQDECK)
        city = next(g for g in rank_goals(self.player, self.game) if g.kind == CITY)
        self.assertAlmostEqual(city.production_pips, 12)

    def test_income_policy_favors_resources_we_produce(self):
        self.player.goal_policy = 'income'
        self.assertEqual(self.player.build_goal(self.game), CITY_COST_FREQDECK)
        self.board.map.node_production[0] = Counter({r: 8/36 for r in RESOURCES[:4]})
        self.assertEqual(self.player.build_goal(self.game), SETTLEMENT_COST_FREQDECK)

    def test_near_victory_prefers_shorter_path_to_point(self):
        self.board.map.node_production[0] = Counter({ORE: 20/36})
        self.board.map.node_production[1] = Counter({WOOD: 1/36})
        self.hand([1, 1, 1, 0, 3])  # Settlement one short, city two short.
        self.assertEqual(self.player.build_goal(self.game), CITY_COST_FREQDECK)
        self.state.player_state['P0_ACTUAL_VICTORY_POINTS'] = 9
        self.assertEqual(self.player.build_goal(self.game), SETTLEMENT_COST_FREQDECK)

    def test_city_limit_removes_city_goal(self):
        self.state.buildings_by_color[Color.RED][CITY] = [2, 3, 4, 5]
        self.hand([0, 0, 0, 2, 3])
        self.assertEqual(self.player.build_goal(self.game), SETTLEMENT_COST_FREQDECK)

    def test_settlement_limit_removes_settlement_goal(self):
        self.state.buildings_by_color[Color.RED][SETTLEMENT] = [0, 2, 3, 4, 5]
        self.assertEqual(self.player.build_goal(self.game), CITY_COST_FREQDECK)

    def test_no_settlement_site_falls_back_to_city(self):
        self.board.buildable_node_ids = lambda color: []
        self.assertEqual(self.player.build_goal(self.game), CITY_COST_FREQDECK)

    def test_no_building_available_returns_none(self):
        self.board.buildable_node_ids = lambda color: []
        self.state.buildings_by_color[Color.RED][SETTLEMENT] = []
        self.assertIsNone(self.player.build_goal(self.game))

    def test_goal_recomputed_after_hand_changes(self):
        self.hand([0, 0, 0, 2, 2])
        self.assertEqual(self.player.build_goal(self.game), CITY_COST_FREQDECK)
        self.hand([1, 1, 1, 0, 0])
        self.assertEqual(self.player.build_goal(self.game), SETTLEMENT_COST_FREQDECK)

    def test_protected_variant_saves_near_goal(self):
        self.player.protect_close_goal = True
        self.hand([0, 0, 1, 2, 2])
        self.assertTrue(close_to_goal(self.player, self.game, CITY_COST_FREQDECK))
        end = self.action(ActionType.END_TURN)
        with patch.object(self.player, 'choose_trade', return_value=None):
            self.assertEqual(self.player.decide(self.game,
                             [end, self.action(ActionType.BUY_DEVELOPMENT_CARD)]), end)

    def test_conservative_policy_requires_clear_city_cost_advantage(self):
        self.player.goal_policy = 'conservative'
        self.hand([0, 0, 0, 1, 2])  # City two short, settlement three short.
        self.assertEqual(self.player.build_goal(self.game), SETTLEMENT_COST_FREQDECK)
        self.hand([0, 0, 0, 2, 2])  # City one short, settlement three short.
        self.assertEqual(self.player.build_goal(self.game), CITY_COST_FREQDECK)

    def test_conservative_keeps_settlement_priority_when_both_funded(self):
        self.player.goal_policy = 'conservative'
        self.hand([1, 1, 1, 2, 3])
        self.assertEqual(self.player.build_goal(self.game), SETTLEMENT_COST_FREQDECK)

    def test_trading_uses_selected_city_cost(self):
        self.hand([0, 0, 0, 2, 2])
        with patch.object(self.player, 'choose_trade', return_value=None) as trade:
            actions = [self.action(ActionType.END_TURN)]
            self.player.decide(self.game, actions)
            trade.assert_called_once_with(self.game, actions, CITY_COST_FREQDECK)

    def test_year_of_plenty_targets_dynamic_city_goal(self):
        self.hand([0, 0, 0, 1, 2])
        wanted = self.action(ActionType.PLAY_YEAR_OF_PLENTY, (WHEAT, ORE))
        other = self.action(ActionType.PLAY_YEAR_OF_PLENTY, (WOOD, WOOD))
        self.assertEqual(self.player.decide(self.game, [self.action(ActionType.END_TURN), other, wanted]), wanted)


if __name__ == '__main__':
    unittest.main()
