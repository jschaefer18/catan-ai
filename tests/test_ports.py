import unittest
from types import SimpleNamespace

import networkx as nx
from catanatron import Color
from catanatron.models.board import STATIC_GRAPH
from catanatron.models.enums import Action, ActionType, CITY, SETTLEMENT, BRICK, WOOD, ORE
from catan_ai_player import CatanAIPlayer
from expansion import road_scores
from fallback_planning import fallback_plan
from ports import port_bonus


class PortTests(unittest.TestCase):
    def board(self, ports):
        return SimpleNamespace(buildings={0: (Color.RED, SETTLEMENT)},
            map=SimpleNamespace(port_nodes=ports,
                node_production={0: {BRICK: 24/36, WOOD: 4/36}, 1: {}, 2: {}}))

    def test_matching_surplus_port_beats_unproduced_resource_port(self):
        board = self.board({BRICK: {1}, ORE: {2}})
        self.assertGreater(port_bonus(board, Color.RED, 1), 0)
        self.assertEqual(port_bonus(board, Color.RED, 2), 0)

    def test_already_owned_specific_port_has_no_duplicate_value(self):
        board = self.board({BRICK: {1, 2}})
        board.buildings[2] = (Color.RED, SETTLEMENT)
        self.assertEqual(port_bonus(board, Color.RED, 1), 0)

    def test_existing_generic_port_reduces_specific_port_gain(self):
        board = self.board({BRICK: {1}, None: {2}})
        before = port_bonus(board, Color.RED, 1)
        board.buildings[2] = (Color.RED, SETTLEMENT)
        self.assertLess(port_bonus(board, Color.RED, 1), before)
        self.assertGreater(port_bonus(board, Color.RED, 1), 0)

    def test_generic_port_adds_nothing_when_its_only_export_already_has_two_to_one(self):
        board = self.board({None: {1}, BRICK: {2}})
        board.buildings[2] = (Color.RED, SETTLEMENT)
        self.assertEqual(port_bonus(board, Color.RED, 1), 0)

    def test_city_production_counts_twice_and_bonus_is_capped(self):
        board = self.board({BRICK: {1}})
        board.map.node_production[0] = {BRICK: 12/36, WOOD: 4/36}
        before = port_bonus(board, Color.RED, 1)
        board.buildings[0] = (Color.RED, CITY)
        self.assertGreater(port_bonus(board, Color.RED, 1), before)
        self.assertLessEqual(port_bonus(board, Color.RED, 1), 4)

    def test_opponents_ports_and_production_do_not_count_as_ours(self):
        board = self.board({BRICK: {1, 2}})
        before = port_bonus(board, Color.RED, 1)
        board.buildings[2] = (Color.BLUE, CITY)
        board.map.node_production[2] = {ORE: 20/36}
        self.assertEqual(port_bonus(board, Color.RED, 1), before)

    def test_new_site_production_can_supply_its_port(self):
        board = self.board({ORE: {1}})
        self.assertEqual(port_bonus(board, Color.RED, 1), 0)
        board.map.node_production[1] = {ORE: 24/36}
        self.assertGreater(port_bonus(board, Color.RED, 1), 0)

    def test_port_value_guides_settlement_roads_and_fallback_route(self):
        graph = STATIC_GRAPH.subgraph(range(54))
        paths = [p for p in nx.single_source_shortest_path(graph, 0).values() if len(p) == 3]
        a = paths[0]
        b = next(p for p in paths if p[1] != a[1])
        targets = [a[-1], b[-1]]
        edges = [(0, a[1]), (0, b[1])]
        board = SimpleNamespace(buildings={0: (Color.RED, SETTLEMENT)}, roads={},
            board_buildable_ids=set(targets), buildable_edges=lambda color: edges,
            map=SimpleNamespace(land_nodes=set(a+b), port_nodes={BRICK: {targets[0]}},
                node_production={0: {BRICK: 24/36}, **{n: {WOOD: 2/36} for n in targets}}))
        game = SimpleNamespace(state=SimpleNamespace(board=board,
            color_to_index={Color.RED: 0}, player_state={'P0_ROADS_AVAILABLE': 15},
            buildings_by_color={Color.RED: {SETTLEMENT: [0], CITY: []}}))
        player = CatanAIPlayer(Color.RED)
        settlements = [Action(Color.RED, ActionType.BUILD_SETTLEMENT, n) for n in targets]
        self.assertEqual(player.decide(game, settlements), settlements[0])
        roads = [Action(Color.RED, ActionType.BUILD_ROAD, e) for e in edges]
        scores = road_scores(board, Color.RED, roads, lambda n: player.settlement_score(game, n))
        self.assertGreater(scores[roads[0]], scores[roads[1]])
        self.assertEqual(fallback_plan(player, game).target, targets[0])
        player.port_aware_expansion = False
        self.assertEqual(player.settlement_score(game, targets[0]), player.settlement_score(game, targets[1]))


if __name__ == '__main__':
    unittest.main()
