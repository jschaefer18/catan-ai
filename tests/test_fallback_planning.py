import unittest
from unittest.mock import patch

from catanatron import Color, Game, RandomPlayer
from catanatron.models.actions import generate_playable_actions
from catanatron.models.enums import ActionType, ActionPrompt, CITY, SETTLEMENT, RESOURCES
from catanatron.models.decks import DEVELOPMENT_CARD_COST_FREQDECK
from catan_ai_player import CatanAIPlayer
from fallback_planning import fallback_plan
from play_analysis import planning_context, play_analysis


class FallbackTests(unittest.TestCase):
    def setUp(self):
        self.player = CatanAIPlayer(Color.RED)
        self.game = Game([self.player, RandomPlayer(Color.BLUE)], seed=42)
        state = self.game.state
        self.board = state.board
        self.board.build_settlement(Color.RED, 0, initial_build_phase=True)
        self.board.build_city(Color.RED, 0)
        state.buildings_by_color[Color.RED][CITY] = [0]
        state.is_initial_build_phase = False
        state.current_player_index = state.current_turn_index = state.color_to_index[Color.RED]
        state.current_prompt = ActionPrompt.PLAY_TURN
        self.key = f'P{state.color_to_index[Color.RED]}'
        state.player_state[f'{self.key}_HAS_ROLLED'] = True
        self.hand([0, 16, 1, 1, 0])

    def hand(self, hand):
        for resource, count in zip(RESOURCES, hand):
            self.game.state.player_state[f'{self.key}_{resource}_IN_HAND'] = count
        self.game.state.resource_freqdeck = [19-n for n in hand]

    def actions(self):
        return generate_playable_actions(self.game.state)

    def no_offers(self):
        self.player._trade_turn = (self.game.id, self.game.state.num_turns)
        self.player._offers = {1, 2}

    def test_no_goal_trades_builds_route_and_settlement_with_engine(self):
        self.assertIsNone(self.player.build_goal(self.game))
        plan = fallback_plan(self.player, self.game)
        self.assertEqual(plan.kind, 'expand_to_settlement')
        self.assertGreater(plan.roads_needed, 0)
        self.assertEqual(plan.cost[:2], (plan.roads_needed+1,) * 2)
        chosen = []
        for _ in range(12):
            self.no_offers()
            actions = self.actions()
            action = self.player.decide(self.game, actions)
            self.assertIn(action, actions)
            self.game.playable_actions = actions
            self.game.execute(action)
            chosen.append(action.action_type)
            if action.action_type == ActionType.BUILD_SETTLEMENT:
                break
        self.assertEqual(chosen[0], ActionType.MARITIME_TRADE)
        self.assertIn(ActionType.BUILD_ROAD, chosen)
        self.assertEqual(chosen[-1], ActionType.BUILD_SETTLEMENT)

    def test_no_route_trades_toward_card(self):
        self.board.board_buildable_ids.clear()
        self.hand([0, 4, 1, 0, 1])
        self.no_offers()
        self.assertEqual(fallback_plan(self.player, self.game).kind, 'development_card')
        action = self.player.decide(self.game, self.actions())
        self.assertEqual(action.action_type, ActionType.MARITIME_TRADE)
        self.assertEqual(action.value[-1], 'WHEAT')

    def test_two_cards_prevent_no_goal_purchase_and_trades_for_more(self):
        self.board.board_buildable_ids.clear()
        self.hand([0, 8, 1, 1, 1])
        self.game.state.player_state[f'{self.key}_KNIGHT_IN_HAND'] = 2
        self.assertIsNone(fallback_plan(self.player, self.game))
        self.assertEqual(self.player.decide(self.game, self.actions()).action_type, ActionType.END_TURN)

    def test_victory_points_do_not_count_toward_card_limit(self):
        self.board.board_buildable_ids.clear()
        self.game.state.player_state[f'{self.key}_VICTORY_POINT_IN_HAND'] = 2
        self.hand([0, 0, 1, 1, 1])
        self.assertEqual(self.player.decide(self.game, self.actions()).action_type, ActionType.BUY_DEVELOPMENT_CARD)

    def test_no_cards_in_bank_does_not_create_card_goal(self):
        self.board.board_buildable_ids.clear()
        self.game.state.development_listdeck.clear()
        self.assertIsNone(fallback_plan(self.player, self.game))

    def test_not_enough_road_pieces_uses_card_goal(self):
        self.game.state.player_state[f'{self.key}_ROADS_AVAILABLE'] = 1
        self.assertEqual(fallback_plan(self.player, self.game).kind, 'development_card')

    def test_settlement_piece_limit_prevents_expansion_goal(self):
        self.game.state.buildings_by_color[Color.RED][SETTLEMENT] = [1, 2, 3, 4, 5]
        self.assertEqual(fallback_plan(self.player, self.game).kind, 'development_card')

    def test_enemy_roads_block_expansion(self):
        for edge in list(self.board.buildable_edges(Color.RED)):
            self.board.roads[edge] = self.board.roads[edge[::-1]] = Color.BLUE
        self.board.buildable_edges_cache.clear()
        self.assertEqual(fallback_plan(self.player, self.game).kind, 'development_card')

    def test_funded_building_keeps_resource_priority(self):
        self.board.buildings[0] = (Color.RED, SETTLEMENT)
        self.game.state.buildings_by_color[Color.RED][CITY] = []
        self.game.state.buildings_by_color[Color.RED][SETTLEMENT] = [0]
        self.hand([0, 0, 0, 2, 3])
        with patch('catan_ai_player.fallback_plan') as fallback:
            self.assertEqual(self.player.resource_goal(self.game), self.player.build_goal(self.game))
            fallback.assert_not_called()

    def test_discard_protects_fallback_card_resources(self):
        self.player.trade_aware_discards = False
        self.board.board_buildable_ids.clear()
        self.hand([0, 5, 1, 1, 1])
        from catanatron.models.enums import Action
        actions = [Action(Color.RED, ActionType.DISCARD_RESOURCE, r) for r in RESOURCES[1:]]
        self.assertEqual(self.player.resource_goal(self.game), DEVELOPMENT_CARD_COST_FREQDECK)
        self.assertEqual(self.player.decide(self.game, actions).value, 'BRICK')

    def test_analyzer_explains_missing_building_goal_and_route(self):
        context = planning_context(self.player, self.game)
        self.assertIsNone(context['building_goal'])
        self.assertIn('no settlements available to upgrade', context['reason'])
        self.assertEqual(context['fallback']['kind'], 'expand_to_settlement')


class AnalyzerTests(unittest.TestCase):
    def test_observing_preserves_actions_and_separates_random_outcomes(self):
        def make_game():
            return Game([CatanAIPlayer(Color.RED), RandomPlayer(Color.BLUE)], seed=43)
        normal = make_game()
        normal.play()
        observed = make_game()
        result = play_analysis(observed, lambda line: None)
        self.assertEqual(normal.state.action_records, observed.state.action_records)
        rolls = [r for r in result['decisions'] if r['action']['type'] == 'ROLL']
        self.assertTrue(rolls)
        self.assertIsNone(rolls[0]['action']['value'])
        self.assertEqual(len(rolls[0]['result']), 2)
        self.assertIn('knights_played', rolls[0]['before']['RED'])
        self.assertIn('production_pips', rolls[0]['before']['RED'])
        buys = [r for r in result['decisions'] if r['action']['type'] == 'BUY_DEVELOPMENT_CARD']
        self.assertTrue(buys)
        self.assertIsNone(buys[0]['action']['value'])
        self.assertIsNotNone(buys[0]['result'])


if __name__ == '__main__':
    unittest.main()
