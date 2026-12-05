import unittest

from catanatron import Color, Game, RandomPlayer
from catan_ai_player import (
    CatanAIPlayer,
    FrontierBuilderPlayer,
    RoadBaronPlayer,
)


class StrategyPlayerTests(unittest.TestCase):
    def test_archetypes_keep_balanced_player_as_their_base(self):
        self.assertTrue(issubclass(RoadBaronPlayer, CatanAIPlayer))
        self.assertTrue(issubclass(FrontierBuilderPlayer, CatanAIPlayer))
        self.assertEqual(RoadBaronPlayer.road_race_gap, 99)
        self.assertEqual(RoadBaronPlayer.road_race_min_income, 0)
        self.assertEqual(RoadBaronPlayer.goal_policy, 'expansion')
        self.assertTrue(RoadBaronPlayer.expand_with_open_site)
        self.assertEqual(FrontierBuilderPlayer.goal_policy, 'expansion')
        self.assertTrue(FrontierBuilderPlayer.expand_with_open_site)

    def test_both_archetypes_complete_legal_games(self):
        for player_class in (RoadBaronPlayer, FrontierBuilderPlayer):
            with self.subTest(player=player_class.__name__):
                game = Game([player_class(Color.RED)] + [
                    RandomPlayer(color) for color in
                    (Color.BLUE, Color.WHITE, Color.ORANGE)
                ], seed=73)
                game.play()
                self.assertLessEqual(game.state.num_turns, 1000)


if __name__ == '__main__':
    unittest.main()
