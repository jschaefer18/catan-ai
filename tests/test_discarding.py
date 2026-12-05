import unittest
from collections import Counter
from types import SimpleNamespace
from unittest.mock import patch

from catanatron import Color, Game, RandomPlayer
from catanatron.game import is_valid_action
from catanatron.models.decks import CITY_COST_FREQDECK, SETTLEMENT_COST_FREQDECK
from catanatron.models.enums import Action, ActionType, RESOURCES, CITY, SETTLEMENT, WOOD, BRICK, SHEEP, WHEAT, ORE
from catan_ai_player import CatanAIPlayer
from discarding import choose_discard


class DiscardTests(unittest.TestCase):
    def setUp(self):
        self.player = CatanAIPlayer(Color.RED)
        self.player.trade_aware_discards = False
        fallback = patch('catan_ai_player.fallback_plan', return_value=None)
        fallback.start()
        self.addCleanup(fallback.stop)
        self.board = SimpleNamespace(
            buildings={0: (Color.RED, SETTLEMENT)},
            map=SimpleNamespace(node_production={0: Counter({WOOD: 5/36, ORE: 3/36})}),
            buildable_node_ids=lambda color: [1])
        self.state = SimpleNamespace(board=self.board, is_initial_build_phase=False,
            color_to_index={Color.RED: 0}, player_state={'P0_ACTUAL_VICTORY_POINTS': 2},
            buildings_by_color={Color.RED: {SETTLEMENT: [0], CITY: []}})
        self.board.map.node_production[1] = Counter({WHEAT: 4/36})
        self.game = SimpleNamespace(state=self.state, vps_to_win=10)

    def hand(self, counts):
        self.state.player_state.update({f'P0_{r}_IN_HAND': n for r, n in zip(RESOURCES, counts)})
        return [Action(Color.RED, ActionType.DISCARD_RESOURCE, r)
                for r, n in zip(RESOURCES, counts) if n]

    def test_preserves_funded_settlement_through_full_discard_sequence(self):
        hand = [1, 1, 1, 1, 4]
        for _ in range(4):
            action = self.player.decide(self.game, self.hand(hand))
            self.assertEqual(action.value, ORE)
            hand[RESOURCES.index(action.value)] -= 1
        self.assertEqual(hand, SETTLEMENT_COST_FREQDECK)

    def test_preserves_city_over_surplus_wood(self):
        actions = self.hand([3, 0, 0, 2, 3])
        self.assertEqual(self.player.build_goal(self.game), CITY_COST_FREQDECK)
        self.assertEqual(self.player.decide(self.game, actions).value, WOOD)

    def test_largest_surplus_before_production_tiebreak(self):
        actions = self.hand([2, 3, 1, 1, 1])
        self.assertEqual(self.player.decide(self.game, actions).value, BRICK)

    def test_forced_goal_loss_keeps_hard_to_replace_resource(self):
        actions = self.hand([0, 0, 0, 2, 3])
        with patch.object(self.player, 'build_goal', return_value=CITY_COST_FREQDECK):
            self.assertEqual(self.player.decide(self.game, actions).value, ORE)

    def test_no_goal_uses_surplus_and_own_income_only(self):
        actions = self.hand([2, 2, 0, 0, 0])
        self.board.buildable_node_ids = lambda color: []
        self.state.buildings_by_color[Color.RED][SETTLEMENT] = []
        self.board.buildings[2] = (Color.BLUE, CITY)
        # No opponent hand or even opponent production is needed.
        self.assertEqual(self.player.decide(self.game, actions).value, WOOD)

    def test_city_income_counts_twice(self):
        actions = self.hand([1, 0, 0, 0, 1])
        self.board.buildings[1] = (Color.RED, CITY)
        self.board.map.node_production[1] = Counter({ORE: 2/36})
        with patch.object(self.player, 'build_goal', return_value=None):
            self.assertEqual(self.player.decide(self.game, actions).value, ORE)

    def test_only_legal_candidates_and_stable_ties(self):
        actions = self.hand([0, 2, 2, 0, 0])
        with patch.object(self.player, 'build_goal', return_value=None):
            self.assertEqual(self.player.decide(self.game, actions).value, BRICK)
            self.assertEqual(self.player.decide(self.game, actions[::-1]).value, BRICK)
            self.assertEqual(self.player.decide(self.game, actions[1:]).value, SHEEP)

    def test_non_discard_does_not_inspect_state(self):
        self.assertIsNone(choose_discard(self.player, None,
                          [Action(Color.RED, ActionType.END_TURN, None)]))

    def test_goal_recomputed_after_each_discard(self):
        actions = self.hand([3, 0, 0, 2, 3])
        with patch.object(self.player, 'build_goal', side_effect=[CITY_COST_FREQDECK, SETTLEMENT_COST_FREQDECK]) as goal:
            self.assertEqual(self.player.decide(self.game, actions).value, WOOD)
            self.assertEqual(self.player.decide(self.game, self.hand([2, 0, 0, 2, 3])).value, ORE)
            self.assertEqual(goal.call_count, 2)

    def test_full_games_include_legal_discards(self):
        discards = 0
        def checked(player, game, actions):
            nonlocal discards
            action = player.decide(game, actions)
            self.assertTrue(is_valid_action(actions, game.state, action))
            if player.color == Color.RED and action.action_type == ActionType.DISCARD_RESOURCE:
                discards += 1
            return action
        for seed in range(3):
            game = Game([CatanAIPlayer(Color.RED)] + [RandomPlayer(c) for c in
                        (Color.BLUE, Color.WHITE, Color.ORANGE)], seed=seed)
            game.play(decide_fn=checked)
        self.assertGreater(discards, 0)


    def test_engine_completes_out_of_turn_discard_sequence(self):
        game = Game([CatanAIPlayer(c) for c in Color], seed=12)
        while game.state.is_initial_build_phase:
            game.play_tick()
        roller = game.state.current_color()
        color = next(c for c in game.state.colors if c != roller)
        key = f'P{game.state.color_to_index[color]}'
        # Set up an eight-card hand, conserving cards in the bank.
        for index, (resource, count) in enumerate(zip(RESOURCES, [3, 0, 0, 2, 3])):
            old = game.state.player_state[f'{key}_{resource}_IN_HAND']
            game.state.player_state[f'{key}_{resource}_IN_HAND'] = count
            game.state.resource_freqdeck[index] += old - count
        roll = next(a for a in game.playable_actions if a.action_type == ActionType.ROLL)
        with patch('catanatron.apply_action.roll_dice', return_value=(1, 6)):
            game.execute(roll)
        self.assertEqual(game.state.current_color(), color)
        self.assertEqual(game.state.colors[game.state.current_turn_index], roller)
        discarded = []
        while game.state.is_discarding:
            action = game.state.current_player().decide(game, game.playable_actions)
            self.assertIn(action, game.playable_actions)
            discarded.append(action.value)
            game.execute(action)
        self.assertEqual(len(discarded), 4)
        self.assertEqual(discarded[:3], [WOOD] * 3)
        self.assertEqual(game.state.current_color(), roller)

if __name__ == '__main__':
    unittest.main()
