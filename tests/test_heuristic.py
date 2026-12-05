import unittest
from types import SimpleNamespace
from catanatron import Color, Game, RandomPlayer
from catanatron.models.enums import Action, ActionType, SETTLEMENT
from catan_ai_player import CatanAIPlayer
from catanatron.game import is_valid_action


class HeuristicTests(unittest.TestCase):
    def test_missing_resource_and_production(self):
        player = CatanAIPlayer(Color.RED)
        board = SimpleNamespace(buildings={0: (Color.RED, SETTLEMENT)},
            map=SimpleNamespace(node_production={0: {'WOOD': 5/36},
                1: {'WOOD': 5/36}, 2: {'ORE': 5/36}, 3: {'WOOD': 10/36}}))
        game = SimpleNamespace(state=SimpleNamespace(board=board))
        actions = [Action(Color.RED, ActionType.BUILD_SETTLEMENT, n) for n in (1, 2)]
        self.assertEqual(player.decide(game, actions), actions[1])
        actions.append(Action(Color.RED, ActionType.BUILD_SETTLEMENT, 3))
        # Missing ore now outweighs still more wood production.
        self.assertEqual(player.decide(game, actions), actions[1])

    def test_game_actions_legal(self):
        game = Game([CatanAIPlayer(Color.RED), RandomPlayer(Color.BLUE),
            RandomPlayer(Color.WHITE), RandomPlayer(Color.ORANGE)], seed=42)
        def checked(player, game, actions):
            action = player.decide(game, actions)
            self.assertTrue(is_valid_action(actions, game.state, action))
            return action
        game.play(decide_fn=checked)


if __name__ == '__main__':
    unittest.main()
