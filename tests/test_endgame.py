import unittest
from unittest.mock import patch

from catanatron import Color, Game, RandomPlayer
from catanatron.models.actions import generate_playable_actions
from catanatron.models.enums import Action, ActionType, ActionPrompt, SETTLEMENT, RESOURCES
from catanatron.state_functions import get_player_freqdeck
from catan_ai_player import CatanAIPlayer
from benchmarks.players.before_endgame import CatanAIPlayer as Previous
from endgame import winning_build_plan


class EndgameTests(unittest.TestCase):
    def setUp(self):
        self.player = CatanAIPlayer(Color.RED)
        self.game = Game([self.player, RandomPlayer(Color.BLUE)], seed=42)
        self.state = self.game.state
        self.board = self.state.board
        self.board.build_settlement(Color.RED, 0, initial_build_phase=True)
        self.board.build_road(Color.RED, (0, 1))
        self.board.build_road(Color.RED, (1, 2))
        self.state.buildings_by_color[Color.RED][SETTLEMENT] = [0]
        self.key = f'P{self.state.color_to_index[Color.RED]}'
        self.state.player_state[f'{self.key}_ROADS_AVAILABLE'] = 13
        self.state.player_state[f'{self.key}_ACTUAL_VICTORY_POINTS'] = 9
        self.state.player_state[f'{self.key}_VICTORY_POINTS'] = 8
        self.state.is_initial_build_phase = False
        self.state.current_player_index = self.state.current_turn_index = self.state.color_to_index[Color.RED]
        self.state.current_prompt = ActionPrompt.PLAY_TURN
        self.state.player_state[f'{self.key}_HAS_ROLLED'] = True
        self.hand([0, 5, 1, 1, 1])

    def hand(self, values):
        for r, n in zip(RESOURCES, values):
            self.state.player_state[f'{self.key}_{r}_IN_HAND'] = n
        self.state.resource_freqdeck = [19-n for n in values]
        self.game.playable_actions = generate_playable_actions(self.state)

    def execute_plan(self, plan):
        for action in plan.actions:
            self.assertIn(action, self.game.playable_actions)
            self.game.execute(action)
        self.assertEqual(self.game.winning_color(), Color.RED)

    def test_missed_win_trades_then_builds_before_card_purchase(self):
        previous = Previous(Color.RED)
        previous.before(self.game)
        self.assertEqual(previous.decide(self.game, self.game.playable_actions).action_type,
                         ActionType.BUY_DEVELOPMENT_CARD)
        plan = self.player.winning_plan(self.game, self.game.playable_actions)
        self.assertEqual([a.action_type for a in plan.actions],
                         [ActionType.MARITIME_TRADE, ActionType.BUILD_SETTLEMENT])
        self.assertEqual(self.player.decide(self.game, self.game.playable_actions), plan.actions[0])
        # Replanning after the first action must still finish the game.
        while self.game.winning_color() is None:
            self.game.execute(self.player.decide(self.game, self.game.playable_actions))
        self.assertEqual(self.game.winning_color(), Color.RED)

    def test_two_trades_can_complete_winning_city(self):
        self.hand([0, 8, 0, 0, 3])
        plan = self.player.winning_plan(self.game, self.game.playable_actions)
        self.assertEqual(len(plan.actions), 3)
        self.assertEqual(plan.actions[-1].action_type, ActionType.BUILD_CITY)
        self.execute_plan(plan)

    def test_existing_port_rate_is_used(self):
        self.hand([0, 3, 1, 1, 0])
        self.assertIsNone(self.player.winning_plan(self.game, self.game.playable_actions))
        with patch.object(self.board, 'get_player_port_resources', return_value={'BRICK'}):
            self.game.playable_actions = generate_playable_actions(self.state)
            plan = self.player.winning_plan(self.game, self.game.playable_actions)
            self.assertEqual(sum(r is not None for r in plan.actions[0].value[:4]), 2)
            self.execute_plan(plan)

    def test_no_spending_on_trades_when_win_is_already_affordable(self):
        self.hand([1, 5, 1, 1, 1])
        plan = self.player.winning_plan(self.game, self.game.playable_actions)
        self.assertEqual(len(plan.actions), 1)
        self.assertEqual(plan.actions[0].action_type, ActionType.BUILD_SETTLEMENT)

    def test_bank_shortage_prevents_false_guarantee(self):
        self.state.resource_freqdeck[RESOURCES.index('WOOD')] = 0
        self.game.playable_actions = generate_playable_actions(self.state)
        self.assertIsNone(self.player.winning_plan(self.game, self.game.playable_actions))

    def test_search_does_not_mutate_game_or_random_stream(self):
        before = (dict(self.state.player_state), dict(self.board.roads),
                  list(self.state.resource_freqdeck), self.game.random.getstate(),
                  list(self.state.action_records))
        self.assertIsNotNone(self.player.winning_plan(self.game, self.game.playable_actions))
        after = (dict(self.state.player_state), dict(self.board.roads),
                 list(self.state.resource_freqdeck), self.game.random.getstate(),
                 list(self.state.action_records))
        self.assertEqual(before, after)

    def test_does_not_speculate_about_card_draws_or_more_than_two_trades(self):
        self.hand([0, 12, 0, 0, 2])  # City needs one ore and two wheat: three trades.
        self.assertIsNone(self.player.winning_plan(self.game, self.game.playable_actions))
        self.hand([0, 0, 1, 1, 1])  # A dev draw might win, but is not guaranteed.
        self.assertIsNone(self.player.winning_plan(self.game, self.game.playable_actions))

    def test_forced_decisions_and_earlier_game_are_untouched(self):
        self.assertIsNone(winning_build_plan(self.player, None,
            [Action(Color.RED, ActionType.DISCARD_RESOURCE, 'BRICK')]))
        self.state.player_state[f'{self.key}_ACTUAL_VICTORY_POINTS'] = 8
        self.assertIsNone(self.player.winning_plan(self.game, self.game.playable_actions))

    def test_analyzer_shows_the_guaranteed_line(self):
        from play_analysis import play_analysis
        lines = []
        report = play_analysis(self.game, lines.append)
        self.assertEqual(report['winner'], 'RED')
        self.assertEqual([a['type'] for a in report['decisions'][0]['winning_plan']],
                         ['MARITIME_TRADE', 'BUILD_SETTLEMENT'])
        self.assertTrue(any('Guaranteed winning line:' in line for line in lines))


if __name__ == '__main__':
    unittest.main()
