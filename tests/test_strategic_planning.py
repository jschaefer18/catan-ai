import unittest
from unittest.mock import patch

from catanatron import Color, Game, RandomPlayer
from catanatron.models.enums import Action, ActionType, CITY, SETTLEMENT, RESOURCES
from catanatron.models.decks import SETTLEMENT_COST_FREQDECK, CITY_COST_FREQDECK
from catan_ai_player import CatanAIPlayer
from development import choose_purchase


class StrategicPlanningTests(unittest.TestCase):
    def setUp(self):
        self.player = CatanAIPlayer(Color.RED)
        self.player.strategic_planning = True
        self.game = Game([self.player, RandomPlayer(Color.BLUE)], seed=42)
        self.state = self.game.state
        self.board = self.state.board
        self.key = f'P{self.state.color_to_index[Color.RED]}'
        self.state.is_initial_build_phase = False
        self.state.player_state[f'{self.key}_ACTUAL_VICTORY_POINTS'] = 2
        self.buy = Action(Color.RED, ActionType.BUY_DEVELOPMENT_CARD, None)

    def hand(self, values):
        for r, n in zip(RESOURCES, values):
            self.state.player_state[f'{self.key}_{r}_IN_HAND'] = n

    def test_default_restores_previous_planning_but_keeps_site_policy(self):
        player = CatanAIPlayer(Color.RED)
        self.assertFalse(player.strategic_planning)
        self.assertTrue(player.bottleneck_settlements)
        self.board.build_settlement(Color.RED, 0, initial_build_phase=True)
        self.state.buildings_by_color[Color.RED][SETTLEMENT] = [0]
        self.hand([0, 3, 1, 1, 0])
        self.assertIsNone(player.expansion_plan(self.game))
        self.assertEqual(player.resource_goal(self.game), CITY_COST_FREQDECK)
        self.hand([0, 3, 1, 1, 1])
        player._building_trade = (self.state.num_turns, tuple(SETTLEMENT_COST_FREQDECK))
        self.assertEqual(choose_purchase(player, self.game, [self.buy], SETTLEMENT_COST_FREQDECK), self.buy)
        self.board.buildings = {4: (Color.RED, CITY), 19: (Color.RED, CITY)}
        self.assertGreater(player.settlement_score(self.game, 6), player.settlement_score(self.game, 0))

    def test_logged_settlement_choice_prefers_wood_at_six_over_more_brick(self):
        self.board.buildings = {4: (Color.RED, CITY), 19: (Color.RED, CITY)}
        self.assertGreater(self.player.settlement_score(self.game, 6),
                           self.player.settlement_score(self.game, 0))
        actions = [Action(Color.RED, ActionType.BUILD_SETTLEMENT, node) for node in (0, 6)]
        self.assertEqual(self.player.decide(self.game, actions).value, 6)

    def test_bonus_tapers_after_wood_supply_is_established(self):
        self.board.buildings = {4: (Color.RED, CITY), 19: (Color.RED, CITY)}
        missing = self.player.settlement_score(self.game, 6)
        self.board.buildings[23] = (Color.RED, CITY)
        self.assertLess(self.player.settlement_score(self.game, 6), missing)

    def test_logged_trade_then_card_purchase_is_blocked(self):
        self.board.buildings = {4: (Color.RED, CITY), 19: (Color.RED, CITY)}
        self.hand([0, 3, 1, 1, 1])
        with patch.object(self.board, 'buildable_node_ids', return_value=[0, 6]):
            self.assertIsNone(choose_purchase(self.player, self.game, [self.buy], SETTLEMENT_COST_FREQDECK))

    def test_cards_still_allowed_when_building_reserve_is_preserved(self):
        self.hand([1, 1, 2, 2, 1])
        self.assertEqual(choose_purchase(self.player, self.game, [self.buy], SETTLEMENT_COST_FREQDECK), self.buy)

    def test_trade_commitment_protects_nearby_city(self):
        self.hand([0, 0, 1, 1, 3])
        self.player._building_trade = (self.state.num_turns, tuple(CITY_COST_FREQDECK))
        self.assertIsNone(choose_purchase(self.player, self.game, [self.buy], CITY_COST_FREQDECK))
        self.state.num_turns += 1
        with patch.object(self.player, 'expansion_plan', return_value=None):
            self.assertEqual(choose_purchase(self.player, self.game, [self.buy], CITY_COST_FREQDECK), self.buy)

    def test_expansion_competes_while_city_upgrade_still_exists(self):
        self.board.build_settlement(Color.RED, 0, initial_build_phase=True)
        self.state.buildings_by_color[Color.RED][SETTLEMENT] = [0]
        self.hand([0, 3, 1, 1, 0])
        self.assertEqual(self.player.build_goal(self.game), CITY_COST_FREQDECK)
        route = self.player.expansion_plan(self.game)
        self.assertIsNotNone(route)
        self.assertLessEqual(route.roads_needed, 3)
        self.assertEqual(self.player.resource_goal(self.game), list(route.cost))

    def test_funded_city_and_near_victory_keep_priority(self):
        self.board.build_settlement(Color.RED, 0, initial_build_phase=True)
        self.state.buildings_by_color[Color.RED][SETTLEMENT] = [0]
        self.hand([0, 3, 1, 2, 3])
        self.assertIsNone(self.player.expansion_plan(self.game))

        self.hand([0, 3, 1, 1, 0])
        self.state.player_state[f'{self.key}_ACTUAL_VICTORY_POINTS'] = 8
        self.assertIsNone(self.player.expansion_plan(self.game))

    def test_three_road_bottleneck_route_competes_despite_closer_noncritical_site(self):
        for node, edge in ((4, (4, 5)), (19, (19, 20))):
            self.board.build_settlement(Color.RED, node, initial_build_phase=True)
            self.board.build_road(Color.RED, edge)
        self.state.buildings_by_color[Color.RED][SETTLEMENT] = [4, 19]
        self.board.board_buildable_ids.intersection_update({0, 6})
        self.hand([0, 2, 3, 1, 0])
        route = self.player.expansion_plan(self.game)
        self.assertIsNotNone(route)
        self.assertEqual(route.target, 6)
        self.assertEqual(route.roads_needed, 3)


if __name__ == '__main__':
    unittest.main()
