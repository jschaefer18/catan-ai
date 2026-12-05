import unittest
from types import SimpleNamespace
from unittest.mock import patch
from collections import Counter
import networkx as nx
from catanatron import Color
from catanatron.models.board import STATIC_GRAPH
from catanatron.models.enums import Action, ActionType, SETTLEMENT, CITY, WOOD
from expansion import road_scores
from catan_ai_player import CatanAIPlayer
from catanatron.models.decks import SETTLEMENT_COST_FREQDECK, CITY_COST_FREQDECK


class ExpansionTests(unittest.TestCase):
    def setUp(self):
        endgame = patch.object(CatanAIPlayer, 'endgame_finisher', False)
        endgame.start()
        self.addCleanup(endgame.stop)
        policy = patch.object(CatanAIPlayer, 'strategic_planning', False)
        policy.start()
        self.addCleanup(policy.stop)

    def fixture(self):
        graph = STATIC_GRAPH.subgraph(range(54))
        target = next(n for n, d in nx.single_source_shortest_path_length(graph, 0).items() if d == 3)
        path = nx.shortest_path(graph, 0, target)
        branch = next(n for n in graph.neighbors(0) if n != path[1])
        board = SimpleNamespace(map=SimpleNamespace(land_nodes=set(path + [branch])),
                                buildings={0: (Color.RED, SETTLEMENT)}, roads={},
                                board_buildable_ids={path[2], path[3]})
        actions = [Action(Color.RED, ActionType.BUILD_ROAD, (0, branch)),
                   Action(Color.RED, ActionType.BUILD_ROAD, (0, path[1]))]
        return board, path, actions

    def test_road_toward_productive_site_beats_dead_end(self):
        board, path, actions = self.fixture()
        scores = road_scores(board, Color.RED, actions, lambda n: 0.3)
        self.assertGreater(scores[actions[1]], scores[actions[0]])

    def test_existing_roads_are_free_distance(self):
        board, path, _ = self.fixture()
        board.roads[(0, path[1])] = board.roads[(path[1], 0)] = Color.RED
        action = Action(Color.RED, ActionType.BUILD_ROAD, (path[1], path[2]))
        scores = road_scores(board, Color.RED, [action], lambda n: 0.3)
        self.assertAlmostEqual(scores[action], 0.3)

    def test_enemy_building_blocks_route(self):
        board, path, actions = self.fixture()
        board.buildings[path[1]] = (Color.BLUE, SETTLEMENT)
        scores = road_scores(board, Color.RED, actions, lambda n: 0.3)
        self.assertEqual(scores[actions[1]], 0)

    def test_enemy_road_blocks_route(self):
        board, path, actions = self.fixture()
        board.roads[(path[1], path[2])] = Color.BLUE
        board.roads[(path[2], path[1])] = Color.BLUE
        scores = road_scores(board, Color.RED, actions, lambda n: 0.3)
        self.assertEqual(scores[actions[1]], 0)

    def test_city_saving_allows_useful_expansion_road(self):
        board, path, actions = self.fixture()
        board.buildable_node_ids = lambda color: []
        board.map.node_production = {n: Counter({WOOD: 0.3}) for n in board.map.land_nodes}
        state = SimpleNamespace(is_initial_build_phase=False, board=board,
            buildings_by_color={Color.RED: {SETTLEMENT: [0], CITY: []}})
        game = SimpleNamespace(state=state)
        end = Action(Color.RED, ActionType.END_TURN, None)
        player = CatanAIPlayer(Color.RED)
        with patch.object(player, 'choose_trade', return_value=None):
            self.assertEqual(player.decide(game, [end] + actions), actions[1])

    def test_selected_settlement_still_reserves_wood_and_brick(self):
        board, path, actions = self.fixture()
        board.buildable_node_ids = lambda color: [path[2]]
        state = SimpleNamespace(is_initial_build_phase=False, board=board,
            buildings_by_color={Color.RED: {SETTLEMENT: [0], CITY: []}})
        game = SimpleNamespace(state=state)
        end = Action(Color.RED, ActionType.END_TURN, None)
        with patch.object(CatanAIPlayer, 'choose_trade', return_value=None), \
                patch.object(CatanAIPlayer, 'build_goal', return_value=SETTLEMENT_COST_FREQDECK):
            self.assertEqual(CatanAIPlayer(Color.RED).decide(game, actions + [end]), end)

    def test_city_goal_does_not_expand_past_open_settlement_site(self):
        board, path, actions = self.fixture()
        board.buildable_node_ids = lambda color: [path[2]]
        game = SimpleNamespace(state=SimpleNamespace(board=board))
        end = Action(Color.RED, ActionType.END_TURN, None)
        player = CatanAIPlayer(Color.RED)
        with patch.object(player, 'build_goal', return_value=CITY_COST_FREQDECK), \
                patch.object(player, 'choose_trade', return_value=None), \
                patch('catan_ai_player.road_scores') as scores:
            self.assertEqual(player.decide(game, actions + [end]), end)
            scores.assert_not_called()

    def test_no_available_sites_means_no_expansion_value(self):
        board, _, actions = self.fixture()
        board.board_buildable_ids = set()
        self.assertEqual(set(road_scores(board, Color.RED, actions, lambda n: 0.3).values()), {0})


if __name__ == '__main__':
    unittest.main()
