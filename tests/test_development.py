import unittest
from unittest.mock import patch

from catanatron import Color, Game, RandomPlayer
from catanatron.models.decks import CITY_COST_FREQDECK, SETTLEMENT_COST_FREQDECK
from catanatron.models.enums import Action, ActionType, RESOURCES, SETTLEMENT, WHEAT, ORE
from catanatron.state_functions import player_key
from catan_ai_player import CatanAIPlayer
from development import choose_development, choose_purchase


class DevelopmentTests(unittest.TestCase):
    def setUp(self):
        self.player = CatanAIPlayer(Color.RED)
        self.player.development_purchase = 'balanced'
        self.game = Game([self.player, RandomPlayer(Color.BLUE), RandomPlayer(Color.WHITE),
                          RandomPlayer(Color.ORANGE)], seed=42)
        self.state = self.game.state
        self.key = player_key(self.state, Color.RED)
        self.goal = patch.object(self.player, 'build_goal', return_value=CITY_COST_FREQDECK)
        self.goal.start()
        self.addCleanup(self.goal.stop)
        self.hand([0, 0, 0, 0, 0])

    def hand(self, values):
        for r, n in zip(RESOURCES, values):
            self.state.player_state[f'{self.key}_{r}_IN_HAND'] = n
        self.state.resource_freqdeck = [19-n for n in values]

    def action(self, kind, value=None):
        return Action(Color.RED, kind, value)

    def choose(self, *actions):
        return choose_development(self.player, self.game, list(actions))

    def test_resource_cards_wait_until_after_roll(self):
        self.hand([0, 0, 0, 1, 2])
        self.assertIsNone(self.choose(self.action(ActionType.ROLL),
                                     self.action(ActionType.PLAY_YEAR_OF_PLENTY, (WHEAT, ORE))))

    def test_plenty_completes_city(self):
        self.hand([0, 0, 0, 1, 2])
        best = self.action(ActionType.PLAY_YEAR_OF_PLENTY, (WHEAT, ORE))
        self.assertEqual(self.choose(self.action(ActionType.PLAY_YEAR_OF_PLENTY, (WHEAT, WHEAT)), best), best)

    def test_plenty_waits_when_goal_already_funded(self):
        self.hand(CITY_COST_FREQDECK)
        self.assertIsNone(self.choose(self.action(ActionType.PLAY_YEAR_OF_PLENTY, (ORE, ORE))))

    def test_monopoly_uses_bank_aggregate(self):
        self.state.resource_freqdeck[RESOURCES.index(ORE)] = 14
        ore = self.action(ActionType.PLAY_MONOPOLY, ORE)
        self.assertEqual(self.choose(self.action(ActionType.PLAY_MONOPOLY, WHEAT), ore), ore)
        # Changing an opponent's hidden hand must not change the decision.
        other = player_key(self.state, Color.BLUE)
        self.state.player_state[f'{other}_WHEAT_IN_HAND'] = 15
        self.assertEqual(self.choose(self.action(ActionType.PLAY_MONOPOLY, WHEAT), ore), ore)

    def test_monopoly_subtracts_own_cards(self):
        self.hand([0, 0, 0, 0, 5])
        self.assertIsNone(self.choose(self.action(ActionType.PLAY_MONOPOLY, ORE)))

    def test_monopoly_can_take_two_to_finish_city(self):
        self.hand([0, 0, 0, 2, 1])
        self.state.resource_freqdeck[RESOURCES.index(ORE)] -= 2
        ore = self.action(ActionType.PLAY_MONOPOLY, ORE)
        self.assertEqual(self.choose(ore), ore)

    def test_knight_frees_own_production_before_roll(self):
        coordinate, tile = next((c, t) for c, t in self.state.board.map.land_tiles.items() if t.resource)
        self.state.board.robber_coordinate = coordinate
        self.state.board.buildings[next(iter(tile.nodes.values()))] = (Color.RED, SETTLEMENT)
        knight = self.action(ActionType.PLAY_KNIGHT_CARD)
        self.assertEqual(self.choose(self.action(ActionType.ROLL), knight), knight)

    def test_knight_takes_army_before_roll(self):
        self.state.player_state[f'{self.key}_PLAYED_KNIGHT'] = 2
        knight = self.action(ActionType.PLAY_KNIGHT_CARD)
        self.assertEqual(self.choose(self.action(ActionType.ROLL), knight), knight)

    def test_knight_waits_before_roll_without_urgent_reason(self):
        self.assertIsNone(self.choose(self.action(ActionType.ROLL), self.action(ActionType.PLAY_KNIGHT_CARD)))

    def test_knight_builds_army_after_roll(self):
        knight = self.action(ActionType.PLAY_KNIGHT_CARD)
        self.assertEqual(self.choose(knight), knight)

    def test_road_card_held_when_no_expansion_value(self):
        with patch('development.road_building_possibilities', return_value=[]):
            self.assertIsNone(self.choose(self.action(ActionType.PLAY_ROAD_BUILDING)))

    def test_balanced_purchase_preserves_near_city(self):
        self.hand([0, 0, 1, 2, 2])
        buy = self.action(ActionType.BUY_DEVELOPMENT_CARD)
        self.assertIsNone(choose_purchase(self.player, self.game, [buy], CITY_COST_FREQDECK))

    def test_balanced_purchase_when_city_distant(self):
        self.hand([0, 0, 1, 1, 1])
        buy = self.action(ActionType.BUY_DEVELOPMENT_CARD)
        self.assertEqual(choose_purchase(self.player, self.game, [buy], CITY_COST_FREQDECK), buy)

    def test_surplus_purchase_preserves_reserved_cards(self):
        self.player.development_purchase = 'surplus'
        buy = self.action(ActionType.BUY_DEVELOPMENT_CARD)
        self.hand([0, 1, 2, 2, 1])
        self.assertEqual(choose_purchase(self.player, self.game, [buy], SETTLEMENT_COST_FREQDECK), buy)
        self.hand([0, 1, 1, 2, 1])
        self.assertIsNone(choose_purchase(self.player, self.game, [buy], SETTLEMENT_COST_FREQDECK))

    def test_eager_purchase_can_spend_toward_near_city(self):
        self.player.development_purchase = 'eager'
        self.hand([0, 0, 1, 2, 2])
        buy = self.action(ActionType.BUY_DEVELOPMENT_CARD)
        self.assertEqual(choose_purchase(self.player, self.game, [buy], CITY_COST_FREQDECK), buy)

    def test_available_city_precedes_eager_purchase(self):
        self.player.development_purchase = 'eager'
        self.state.is_initial_build_phase = False
        node = next(iter(self.state.board.map.land_nodes))
        city = self.action(ActionType.BUILD_CITY, node)
        self.assertEqual(self.player.decide(self.game, [self.action(ActionType.END_TURN),
                         self.action(ActionType.BUY_DEVELOPMENT_CARD), city]), city)

    def test_victory_point_cards_do_not_count_as_stockpile(self):
        self.hand([0, 0, 1, 1, 1])
        self.state.player_state[f'{self.key}_VICTORY_POINT_IN_HAND'] = 2
        buy = self.action(ActionType.BUY_DEVELOPMENT_CARD)
        self.assertEqual(choose_purchase(self.player, self.game, [buy], CITY_COST_FREQDECK), buy)

    def test_purchase_avoids_unplayable_stockpile(self):
        self.hand([0, 0, 1, 1, 1])
        self.state.player_state[f'{self.key}_KNIGHT_IN_HAND'] = 2
        self.assertIsNone(choose_purchase(self.player, self.game,
                         [self.action(ActionType.BUY_DEVELOPMENT_CARD)], CITY_COST_FREQDECK))

    def test_road_card_used_for_productive_expansion(self):
        road = self.action(ActionType.BUILD_ROAD, (0, 1))
        card = self.action(ActionType.PLAY_ROAD_BUILDING)
        with patch('development.road_building_possibilities', return_value=[road]), \
                patch.object(self.player, 'score_roads', return_value={road: 0.2}):
            self.assertEqual(self.choose(card), card)

    def test_knight_held_when_already_holding_army_and_unblocked(self):
        self.state.player_state[f'{self.key}_HAS_ARMY'] = True
        self.state.player_state[f'{self.key}_PLAYED_KNIGHT'] = 3
        self.assertIsNone(self.choose(self.action(ActionType.PLAY_KNIGHT_CARD)))

    def test_unavailable_cards_are_never_invented(self):
        self.state.player_state[f'{self.key}_KNIGHT_IN_HAND'] = 1
        self.assertIsNone(self.choose(self.action(ActionType.ROLL)))

    def test_roll_is_explicit_when_resource_card_held(self):
        self.state.is_initial_build_phase = False
        roll = self.action(ActionType.ROLL)
        self.assertEqual(self.player.decide(self.game,
                         [self.action(ActionType.PLAY_YEAR_OF_PLENTY, (ORE, ORE)), roll]), roll)


if __name__ == '__main__':
    unittest.main()
