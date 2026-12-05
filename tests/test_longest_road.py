import unittest
from unittest.mock import patch
from types import SimpleNamespace

import networkx as nx
from catanatron import Color, Game, RandomPlayer
from catanatron.models.board import STATIC_GRAPH
from catanatron.models.enums import Action, ActionType, CITY, SETTLEMENT, WOOD, BRICK, RESOURCES
from catanatron.models.decks import CITY_COST_FREQDECK, SETTLEMENT_COST_FREQDECK
from catan_ai_player import CatanAIPlayer, RoadBaronPlayer
from longest_road import road_income, road_plans, road_context, race_target, choose_race_road
from development import choose_development


class LongestRoadTests(unittest.TestCase):
    def setUp(self):
        self.player = CatanAIPlayer(Color.RED)
        self.game = Game([self.player, RandomPlayer(Color.BLUE)], seed=42)
        self.board = self.game.state.board
        graph = STATIC_GRAPH.subgraph(self.board.map.land_nodes)
        self.path = max(nx.single_source_shortest_path(graph, 0).values(), key=len)
        self.board.build_settlement(Color.RED, self.path[0], initial_build_phase=True)
        self.key = f'P{self.game.state.color_to_index[Color.RED]}'
        self.game.state.is_initial_build_phase = False
        self.game.state.buildings_by_color[Color.RED][SETTLEMENT] = [self.path[0]]
        self.game.state.player_state[f'{self.key}_ACTUAL_VICTORY_POINTS'] = 2
        self.hand([2, 2, 0, 0, 0])
        self.income = patch('longest_road.road_income', return_value=4)
        self.income.start()
        self.addCleanup(self.income.stop)

    def hand(self, values):
        for resource, count in zip(RESOURCES, values):
            self.game.state.player_state[f'{self.key}_{resource}_IN_HAND'] = count

    def roads(self, count):
        for a, b in zip(self.path[:count], self.path[1:count+1]):
            self.board.build_road(Color.RED, (a, b))
        self.game.state.player_state[f'{self.key}_ROADS_AVAILABLE'] = 15 - count

    def actions(self):
        return [Action(Color.RED, ActionType.BUILD_ROAD, edge)
                for edge in sorted(self.board.buildable_edges(Color.RED))]

    def choose(self, goal=CITY_COST_FREQDECK):
        actions = self.actions()
        return choose_race_road(self.player, self.game, actions, goal, {a: 0 for a in actions})

    def test_one_road_claims_award_and_does_not_mutate_board(self):
        self.roads(4)
        before = (dict(self.board.roads), dict(self.board.road_lengths), self.board.road_color)
        chosen = self.choose()
        self.assertIsNotNone(chosen)
        future = self.board.copy()
        future.build_road(Color.RED, chosen.value)
        self.assertEqual(future.road_color, Color.RED)
        self.assertEqual(before, (dict(self.board.roads), dict(self.board.road_lengths), self.board.road_color))

    def test_two_road_plan_counts_continuity_not_number_of_roads(self):
        self.roads(3)
        plans = road_plans(self.board, Color.RED, self.actions(), 2)
        self.assertTrue(any(p.takes_award and p.steps == 2 for p in plans.values()))
        first = self.choose()
        self.assertTrue(plans[first].takes_award)

    def test_branch_loses_to_continuous_extension(self):
        self.roads(4)
        actions = self.actions()
        plans = road_plans(self.board, Color.RED, actions, 1)
        branches = [a for a, plan in plans.items() if plan.length == 4]
        self.assertTrue(branches)
        # Even a productive branch must not beat actually capturing two points.
        scores = {a: (0.5 if a in branches else 0) for a in actions}
        chosen = choose_race_road(self.player, self.game, actions, None, scores)
        self.assertTrue(plans[chosen].takes_award)

    def test_weak_income_declines_paid_race_but_allows_free_roads(self):
        self.roads(4)
        with patch('longest_road.road_income', return_value=0):
            self.assertIsNone(self.choose())
            self.assertIsNotNone(road_context(self.player, self.game, self.actions(), free=True))

    def test_road_baron_accepts_funded_race_with_low_income(self):
        player = RoadBaronPlayer(Color.RED)
        self.roads(3)
        self.hand([2, 2, 0, 0, 0])
        with patch('longest_road.road_income', return_value=0):
            self.assertIsNotNone(road_context(player, self.game, self.actions()))

    def test_cannot_assume_two_roads_when_only_one_is_affordable(self):
        self.roads(3)
        self.hand([1, 1, 0, 0, 0])
        self.assertIsNone(self.choose(SETTLEMENT_COST_FREQDECK))

    def test_fully_funded_capture_can_spend_settlement_reservations(self):
        self.roads(3)
        self.assertIsNotNone(self.choose(SETTLEMENT_COST_FREQDECK))

    def test_piece_limit_and_last_free_road_bound_search(self):
        self.roads(3)
        self.game.state.player_state[f'{self.key}_ROADS_AVAILABLE'] = 1
        context = road_context(self.player, self.game, self.actions(), free=True)
        self.assertTrue(all(p.steps == 1 and not p.takes_award for p in context[2].values()))
        self.game.state.player_state[f'{self.key}_ROADS_AVAILABLE'] = 12
        self.game.state.is_road_building = True
        self.game.state.free_roads_available = 1
        context = road_context(self.player, self.game, self.actions(), free=True)
        self.assertTrue(all(p.steps == 1 for p in context[2].values()))

    def test_must_exceed_rival_not_tie(self):
        self.roads(4)
        self.board.road_lengths[Color.BLUE] = self.board.road_length = 5
        self.board.road_color = Color.BLUE
        self.assertEqual(race_target(self.board, Color.RED), 6)
        plans = road_plans(self.board, Color.RED, self.actions(), 1)
        self.assertFalse(any(p.takes_award for p in plans.values()))
        self.assertTrue(road_context(self.player, self.game, self.actions())[2][self.choose()].takes_award)

    def test_do_not_chase_unreachable_leader(self):
        self.roads(3)
        self.board.road_lengths[Color.BLUE] = self.board.road_length = 10
        self.board.road_color = Color.BLUE
        self.assertIsNone(self.choose())

    def test_stop_spending_when_award_secure(self):
        self.roads(5)
        self.assertIsNone(self.choose())
        self.board.road_lengths[Color.BLUE] = 4
        self.assertIsNotNone(self.choose())

    def test_enemy_settlement_splits_route(self):
        self.roads(6)
        graph = STATIC_GRAPH.subgraph(self.board.map.land_nodes).copy()
        graph.remove_nodes_from(set(self.path) - {self.path[3]})
        approach = next(p for p in nx.single_source_shortest_path(graph, self.path[3]).values()
                        if len(p) >= 3 and p[-1] in self.board.board_buildable_ids)
        self.board.build_settlement(Color.BLUE, approach[-1], initial_build_phase=True)
        for a, b in zip(approach[::-1], approach[-2::-1]):
            self.board.build_road(Color.BLUE, (a, b))
        self.board.build_settlement(Color.BLUE, self.path[3])
        self.assertLess(self.board.road_lengths[Color.RED], 6)
        # Predicted lengths must match an actual engine placement, including cut.
        plans = road_plans(self.board, Color.RED, self.actions(), 1)
        for action, plan in plans.items():
            future = self.board.copy()
            future.build_road(Color.RED, action.value)
            self.assertEqual(plan.length, future.road_lengths[Color.RED])

    def test_connects_separate_segments(self):
        self.roads(2)
        self.board.build_settlement(Color.RED, self.path[5], initial_build_phase=True)
        for a, b in ((self.path[5], self.path[4]), (self.path[4], self.path[3])):
            self.board.build_road(Color.RED, (a, b))
        bridge = Action(Color.RED, ActionType.BUILD_ROAD, tuple(sorted((self.path[2], self.path[3]))))
        self.hand([1, 1, 0, 0, 0])
        self.assertEqual(self.choose(), bridge)

    def test_funded_settlement_keeps_priority_before_nonwinning_award(self):
        self.roads(4)
        self.hand([1, 1, 1, 1, 0])
        settlement = Action(Color.RED, ActionType.BUILD_SETTLEMENT, self.path[4])
        end = Action(Color.RED, ActionType.END_TURN, None)
        self.assertEqual(self.player.decide(self.game, self.actions() + [settlement, end]), settlement)

    def test_winning_capture_precedes_building_even_without_income(self):
        self.roads(4)
        self.hand([1, 1, 1, 1, 0])
        self.game.state.player_state[f'{self.key}_ACTUAL_VICTORY_POINTS'] = 8
        settlement = Action(Color.RED, ActionType.BUILD_SETTLEMENT, self.path[4])
        end = Action(Color.RED, ActionType.END_TURN, None)
        with patch('longest_road.road_income', return_value=0):
            chosen = self.player.decide(self.game, self.actions() + [settlement, end])
        self.assertEqual(chosen.action_type, ActionType.BUILD_ROAD)
        future = self.board.copy()
        future.build_road(Color.RED, chosen.value)
        self.assertEqual(future.road_color, Color.RED)

    def test_income_requires_both_resources_and_counts_city_twice(self):
        board = SimpleNamespace(buildings={0: (Color.RED, CITY), 1: (Color.BLUE, CITY)},
            map=SimpleNamespace(node_production={0: {WOOD: 2/36, BRICK: 3/36}, 1: {WOOD: 1}}))
        self.assertEqual(road_income(board, Color.RED), 4)
        board.map.node_production[0] = {WOOD: 10/36}
        self.assertEqual(road_income(board, Color.RED), 0)

    def test_free_road_card_can_claim_award_without_expansion_or_income(self):
        self.roads(4)
        self.hand([0, 0, 0, 0, 0])
        card = Action(Color.RED, ActionType.PLAY_ROAD_BUILDING, None)
        with patch('longest_road.road_income', return_value=0), \
                patch('catan_ai_player.road_scores', return_value={a: 0 for a in self.actions()}):
            self.assertEqual(choose_development(self.player, self.game, [card]), card)
            scores = self.player.score_roads(self.game, self.actions(), free=True)
        chosen = max(scores, key=scores.get)
        future = self.board.copy()
        future.build_road(Color.RED, chosen.value)
        self.assertEqual(future.road_color, Color.RED)

    def test_no_road_pieces_means_no_plan(self):
        self.roads(4)
        self.game.state.player_state[f'{self.key}_ROADS_AVAILABLE'] = 0
        self.assertIsNone(road_context(self.player, self.game, self.actions(), free=True))

    def test_defense_does_not_spend_settlement_reservation(self):
        self.roads(5)
        self.board.road_lengths[Color.BLUE] = 4
        self.hand([1, 1, 0, 0, 0])
        self.assertIsNone(self.choose(SETTLEMENT_COST_FREQDECK))


if __name__ == '__main__':
    unittest.main()
