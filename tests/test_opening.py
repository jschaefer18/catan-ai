import unittest
from collections import Counter, defaultdict
from types import SimpleNamespace
import networkx as nx
from catanatron import Color, Game, RandomPlayer
from catanatron.models.board import STATIC_GRAPH
from catanatron.models.enums import RESOURCES, WOOD, BRICK, SHEEP, WHEAT, ORE, SETTLEMENT
from opening import OpeningScorer, OpeningWeights, PIP
from catan_ai_player import CatanAIPlayer
from play_analysis import play_analysis


def board_fixture(tile_numbers=None, production=None, ports=None, buildings=None):
    numbers = tile_numbers or {r: [6, 8] for r in RESOURCES}
    tiles = {i: SimpleNamespace(resource=r, number=n)
             for i, (r, n) in enumerate((r, n) for r, ns in numbers.items() for n in ns)}
    catan_map = SimpleNamespace(land_tiles=tiles, land_nodes=set(range(54)),
        port_nodes=ports or {}, node_production=defaultdict(Counter,
            {n: Counter(p) for n, p in (production or {}).items()}))
    board = SimpleNamespace(map=catan_map, buildings=buildings or {}, roads={},
                            board_buildable_ids=set(range(54)))
    board.is_friendly_node = lambda n, c: n in board.buildings and board.buildings[n][0] == c
    return board, OpeningScorer(catan_map)


class OpeningTests(unittest.TestCase):
    def test_analyzer_explains_opening_candidates_and_selected_highest(self):
        game = Game([CatanAIPlayer(Color.RED)] + [
            RandomPlayer(color) for color in (Color.BLUE, Color.WHITE, Color.ORANGE)
        ], seed=42)
        lines = []

        play_analysis(game, lines.append, max_decisions=1)

        transcript = '\n'.join(lines)
        self.assertIn('opening settlement candidates', transcript.lower())
        self.assertIn('production', transcript.lower())
        self.assertIn('diversity', transcript.lower())
        self.assertIn('port', transcript.lower())
        self.assertIn('[SELECTED; HIGHEST]', transcript)

    def test_supply_uses_probability_not_hex_count(self):
        _, scorer = board_fixture({ORE: [6, 8], SHEEP: [2, 3, 12],
                                   WOOD: [5, 9], BRICK: [5, 9], WHEAT: [5, 9]})
        self.assertGreater(scorer.supply[ORE], scorer.supply[SHEEP])
        self.assertLess(scorer.scarcity[ORE], scorer.scarcity[SHEEP])

    def test_scarce_five_ore_can_beat_common_eight_sheep(self):
        board, scorer = board_fixture({ORE: [3, 5], SHEEP: [6, 8, 6, 8],
                WOOD: [6, 8], BRICK: [6, 8], WHEAT: [6, 8]},
            {0: {SHEEP: 5*PIP}, 5: {ORE: 4*PIP}})
        self.assertGreater(scorer.components(board, Color.RED, 5)['total'],
                           scorer.components(board, Color.RED, 0)['total'])

    def test_better_probability_for_same_resource_wins(self):
        board, scorer = board_fixture(production={0: {ORE: 5*PIP}, 5: {ORE: 4*PIP}})
        self.assertGreater(scorer.components(board, Color.RED, 0)['total'],
                           scorer.components(board, Color.RED, 5)['total'])

    def test_second_settlement_complements_first(self):
        board, scorer = board_fixture(production={10: {WHEAT: 5*PIP},
            0: {WHEAT: 5*PIP}, 5: {ORE: 4*PIP}}, buildings={10: (Color.RED, SETTLEMENT)})
        self.assertGreater(scorer.settlement_score(board, Color.RED, 5),
                           scorer.settlement_score(board, Color.RED, 0))

    def test_weights_can_trade_diversity_for_production(self):
        board, _ = board_fixture(production={10: {WHEAT: 5*PIP},
            0: {WHEAT: 5*PIP}, 5: {ORE: 4*PIP}}, buildings={10: (Color.RED, SETTLEMENT)})
        diverse = OpeningScorer(board.map, OpeningWeights(2, 1))
        productive = OpeningScorer(board.map, OpeningWeights(0, 0))
        self.assertGreater(diverse.settlement_score(board, Color.RED, 5),
                           diverse.settlement_score(board, Color.RED, 0))
        self.assertGreater(productive.settlement_score(board, Color.RED, 0),
                           productive.settlement_score(board, Color.RED, 5))

    def test_matching_port_needs_surplus_production(self):
        board, scorer = board_fixture(production={0: {WHEAT: 8*PIP}, 5: {WHEAT: 3*PIP}},
                                     ports={WHEAT: {0, 5}})
        self.assertGreater(scorer.components(board, Color.RED, 0)['port'], 0)
        self.assertEqual(scorer.components(board, Color.RED, 5)['port'], 0)

    def test_nearby_port_is_discounted_and_blocked_route_removed(self):
        graph = STATIC_GRAPH.subgraph(range(54))
        port = next(n for n, distance in nx.single_source_shortest_path_length(graph, 0).items()
                    if distance == 2)
        board, scorer = board_fixture(production={0: {WHEAT: 8*PIP}}, ports={WHEAT: {port}})
        nearby = scorer.components(board, Color.RED, 0)['port']
        self.assertGreater(nearby, 0)
        self.assertLess(nearby, scorer.port_value(WHEAT, Counter({WHEAT: 8*PIP})))
        for neighbor in graph.neighbors(0):
            board.buildings[neighbor] = (Color.BLUE, SETTLEMENT)
        self.assertEqual(scorer.components(board, Color.RED, 0)['port'], 0)

    def test_port_adjacent_to_new_settlement_is_not_expansion_target(self):
        port = next(iter(STATIC_GRAPH.neighbors(0)))
        board, scorer = board_fixture(production={0: {WHEAT: 8*PIP}}, ports={WHEAT: {port}})
        self.assertEqual(scorer.components(board, Color.RED, 0)['port'], 0)

    def test_absent_resource_is_bounded(self):
        _, scorer = board_fixture({WHEAT: [6]})
        self.assertEqual(scorer.supply[ORE], 0)
        self.assertTrue(all(0.75 <= w <= 1.75 for w in scorer.scarcity.values()))


if __name__ == '__main__':
    unittest.main()
