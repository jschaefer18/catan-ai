"""Controlled public board scenarios for robber policy decisions."""
import unittest
from collections import Counter
from types import SimpleNamespace
from catanatron import Color
from catanatron.models.enums import Action, ActionType, SETTLEMENT, CITY, ORE, WOOD
from catan_ai_player import CatanAIPlayer

R, B, W, O = Color.RED, Color.BLUE, Color.WHITE, Color.ORANGE


def scenario(tiles, buildings, points=(4, 4, 4, 4)):
    # tiles: coordinate -> (resource, dice number, node IDs)
    from catanatron.models.map import number_probability
    land_tiles = {}
    production = {}
    for coordinate, (resource, number, nodes) in tiles.items():
        land_tiles[coordinate] = SimpleNamespace(resource=resource, number=number,
                                                nodes=dict(enumerate(nodes)))
        for node in nodes:
            production.setdefault(node, Counter())[resource] += number_probability(number)
    state = SimpleNamespace(colors=(R, B, W, O), color_to_index={R: 0, B: 1, W: 2, O: 3},
        player_state={f'P{i}_VICTORY_POINTS': vp for i, vp in enumerate(points)},
        board=SimpleNamespace(buildings=buildings,
            map=SimpleNamespace(land_tiles=land_tiles, node_production=production)))
    return SimpleNamespace(state=state, vps_to_win=10)


def move(coordinate, victim):
    return Action(R, ActionType.MOVE_ROBBER, (coordinate, victim))


class RobberTests(unittest.TestCase):
    def setUp(self):
        self.player = CatanAIPlayer(R)

    def choose(self, game, *actions):
        return self.player.decide(game, list(actions))

    def test_close_game_targets_shared_tile(self):
        game = scenario({'single': (WOOD, 6, [1]), 'shared': (WOOD, 6, [2, 3])},
                        {1: (B, SETTLEMENT), 2: (W, SETTLEMENT), 3: (O, SETTLEMENT)})
        self.assertEqual(self.choose(game, move('single', B), move('shared', W)), move('shared', W))

    def test_runaway_leader_and_best_number(self):
        game = scenario({'leader_low': (WOOD, 3, [1]), 'leader_high': (WOOD, 6, [2]),
                         'shared': (WOOD, 6, [3, 4])},
                        {1: (B, SETTLEMENT), 2: (B, SETTLEMENT),
                         3: (W, SETTLEMENT), 4: (O, SETTLEMENT)}, (4, 7, 4, 4))
        self.assertEqual(self.choose(game, move('shared', W), move('leader_low', B),
                                     move('leader_high', B)), move('leader_high', B))

    def test_near_winner_even_without_two_point_lead(self):
        game = scenario({'leader': (WOOD, 6, [1]), 'shared': (WOOD, 6, [2, 3])},
                        {1: (B, SETTLEMENT), 2: (W, SETTLEMENT), 3: (O, SETTLEMENT)}, (8, 9, 8, 8))
        self.assertEqual(self.choose(game, move('shared', W), move('leader', B)), move('leader', B))

    def test_avoid_blocking_self(self):
        game = scenario({'self': (WOOD, 6, [1, 2]), 'safe': (WOOD, 4, [3])},
                        {1: (R, CITY), 2: (B, CITY), 3: (W, SETTLEMENT)})
        self.assertEqual(self.choose(game, move('self', B), move('safe', W)), move('safe', W))

    def test_city_counts_twice(self):
        game = scenario({'settlement': (WOOD, 6, [1]), 'city': (WOOD, 6, [2])},
                        {1: (B, SETTLEMENT), 2: (W, CITY)})
        self.assertEqual(self.choose(game, move('settlement', B), move('city', W)), move('city', W))

    def test_resource_control_bonus_and_threshold(self):
        buildings = {1: (R, CITY), 2: (B, SETTLEMENT), 3: (W, SETTLEMENT)}
        game = scenario({'own': (ORE, 6, [1]), 'rival': (ORE, 6, [2]),
                         'other': (WOOD, 8, [3])}, buildings)
        self.assertEqual(self.choose(game, move('other', W), move('rival', B)), move('rival', B))
        # Below two-thirds supply share: no bonus, tied choices retain input order.
        game.state.board.buildings[1] = (R, SETTLEMENT)
        self.assertEqual(self.choose(game, move('other', W), move('rival', B)), move('other', W))

    def test_victim_prefers_leader_on_same_tile(self):
        game = scenario({'shared': (WOOD, 6, [1, 2])},
                        {1: (B, SETTLEMENT), 2: (W, SETTLEMENT)}, (4, 7, 4, 4))
        self.assertEqual(self.choose(game, move('shared', W), move('shared', B)), move('shared', B))

    def test_control_bonus_requires_productive_rival_tile(self):
        game = scenario({'own': (ORE, 6, [1]), 'rival': (ORE, 12, [2]),
                         'other': (WOOD, 3, [3])},
                        {1: (R, CITY), 2: (B, SETTLEMENT), 3: (W, SETTLEMENT)})
        self.assertEqual(self.choose(game, move('rival', B), move('other', W)), move('other', W))

    def test_control_bonus_does_not_reward_self_blocking(self):
        game = scenario({'own': (ORE, 6, [1]), 'shared': (ORE, 6, [2, 3]),
                         'other': (WOOD, 4, [4])},
                        {1: (R, CITY), 2: (R, CITY), 3: (B, SETTLEMENT), 4: (W, SETTLEMENT)})
        self.assertEqual(self.choose(game, move('shared', B), move('other', W)), move('other', W))

    def test_can_move_without_stealing(self):
        game = scenario({'empty': (WOOD, 6, [])}, {})
        action = move('empty', None)
        self.assertEqual(self.choose(game, action), action)


if __name__ == '__main__':
    unittest.main()
