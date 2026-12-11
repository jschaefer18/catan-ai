import unittest
from dataclasses import dataclass
from types import SimpleNamespace
from unittest.mock import patch

from adaptive_player import AdaptiveCatanAIPlayer
from catan_ai_player import CatanAIPlayer
from catanatron import Color, Game
from catanatron.models.enums import ActionType, KNIGHT


@dataclass(frozen=True)
class FakeAction:
    action_type: object


class AdaptiveRoutingTests(unittest.TestCase):
    def setUp(self):
        self.player = AdaptiveCatanAIPlayer(Color.RED)
        self.game = Game([
            self.player,
            CatanAIPlayer(Color.BLUE),
        ], seed=1)

    def test_knight_within_one_card_of_largest_army_selects_army_profile(self):
        key = f"P{self.game.state.color_to_index[self.player.color]}"
        self.game.state.player_state[f"{key}_PLAYED_KNIGHT"] = 2
        self.game.state.development_listdeck = [KNIGHT]
        buy_card = SimpleNamespace(action_type=ActionType.BUY_DEVELOPMENT_CARD)

        self.assertTrue(self.player._army_opportunity(self.game, [buy_card]))

    def test_largest_army_is_not_a_route_when_too_far_away(self):
        buy_card = SimpleNamespace(action_type=ActionType.BUY_DEVELOPMENT_CARD)
        self.game.state.development_listdeck = [KNIGHT]

        self.assertFalse(self.player._army_opportunity(self.game, [buy_card]))

    def test_army_opportunity_selects_city_army_profile(self):
        with (
            patch.object(self.player, "_road_opportunity", return_value=False),
            patch.object(self.player, "_army_opportunity", return_value=True),
            patch.object(self.player, "_city_opportunity", return_value=False),
        ):
            mode, _ = self.player.select_strategy(self.game, [])

        self.assertEqual(mode, "city_army")

    def test_road_profile_can_route_before_immediate_award_capture(self):
        self.player._experts = {"road_baron": object()}
        road = FakeAction(ActionType.BUILD_ROAD)
        plan = SimpleNamespace(length=5, takes_award=False)
        self.game.state.board.road_color = None

        with patch("adaptive_player.road_context", return_value=(3, 7, {road: plan})):
            self.assertTrue(self.player._road_opportunity(self.game, [road]))

        with patch("adaptive_player.road_context", return_value=(3, 8, {road: plan})):
            self.assertFalse(self.player._road_opportunity(self.game, [road]))


if __name__ == "__main__":
    unittest.main()
