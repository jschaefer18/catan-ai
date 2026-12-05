"""Explainable opening heuristics using public map data only."""
from collections import Counter
from dataclasses import dataclass

import networkx as nx
from catanatron.models.board import STATIC_GRAPH
from catanatron.models.enums import RESOURCES, WHEAT, ORE, SHEEP, CITY
from catanatron.models.map import number_probability


PIP = 1 / 36
# Small demand adjustments: wheat/ore support cities; sheep is easier to surplus.
DEMAND = {resource: 1.0 for resource in RESOURCES}
DEMAND.update({WHEAT: 1.2, ORE: 1.15, SHEEP: 0.9})


@dataclass(frozen=True)
class OpeningWeights:
    """Relative variety bonus and penalty for duplicating existing resources."""
    diversity_pips: float = 3.0
    repeat_penalty: float = 1.0


DEFAULT_OPENING_WEIGHTS = OpeningWeights()


class OpeningScorer:
    def __init__(self, catan_map, weights=None, resource_multipliers=None):
        self.map = catan_map
        self.weights = weights if weights is not None else DEFAULT_OPENING_WEIGHTS
        self.resource_multipliers = resource_multipliers or {}
        self.supply = Counter()
        for tile in catan_map.land_tiles.values():
            if tile.resource is not None:
                self.supply[tile.resource] += number_probability(tile.number)
        average = sum(self.supply.values()) / len(RESOURCES)
        # Bound the rarity bonus: scarce 2/12 tiles should not beat everything.
        self.scarcity = {r: max(0.75, min(1.75, average / self.supply[r]))
                        if self.supply[r] else 1.75 for r in RESOURCES}
        self._graph_key = None
        self._distances = {}

    def owned_production(self, board, color):
        result = Counter()
        for node, (owner, kind) in board.buildings.items():
            if owner == color:
                for resource, amount in self.map.node_production[node].items():
                    result[resource] += amount * (2 if kind == CITY else 1)
        return result

    def expansion_graph(self, board, color):
        key = (color, tuple(board.buildings.items()), tuple(board.roads.items()))
        if key == self._graph_key:
            return self._graph
        graph = STATIC_GRAPH.subgraph(self.map.land_nodes).copy()
        graph.remove_nodes_from([n for n, (owner, _) in board.buildings.items()
                                 if owner != color])
        graph.remove_edges_from([edge for edge, owner in board.roads.items()
                                 if owner != color])
        self._graph_key, self._graph = key, graph
        self._distances = {}
        return graph

    def port_value(self, resource, production):
        if resource is None:
            return min(3 * PIP, sum(max(0, v - 4 * PIP)
                                   for v in production.values()) / 3)
        # Only production beyond four pips is treated as likely trading surplus.
        return min(3 * PIP, max(0, production[resource] - 4 * PIP) / 2)

    def components(self, board, color, node, existing=None, nearby_ports=True):
        existing = self.owned_production(board, color) if existing is None else existing
        production = self.map.node_production[node]
        weighted = sum(amount * self.scarcity[r] * DEMAND[r]
                       * self.resource_multipliers.get(r, 1)
                       / (1 + self.weights.repeat_penalty * existing[r] / (6 * PIP))
                       for r, amount in production.items())
        diversity = self.weights.diversity_pips * PIP * sum(amount > 0 and existing[r] == 0
                                 for r, amount in production.items())
        combined = Counter(existing)
        combined.update(production)
        graph = self.expansion_graph(board, color)
        if node not in self._distances:
            self._distances[node] = nx.single_source_shortest_path_length(graph, node, cutoff=3)
        distances = self._distances[node]
        port_bonus = 0
        for resource, port_nodes in self.map.port_nodes.items():
            for port in port_nodes:
                if port == node or board.is_friendly_node(port, color):
                    discount = 1.0
                elif (nearby_ports and port in board.board_buildable_ids
                      and distances.get(port) in (2, 3)):
                    # A future port must also satisfy the distance rule relative
                    # to this proposed settlement; one road away is too close.
                    discount = {2: 0.35, 3: 0.2}[distances[port]]
                else:
                    continue
                value = self.port_value(resource, combined)
                if board.is_friendly_node(port, color):
                    value -= self.port_value(resource, existing)
                port_bonus = max(port_bonus, discount * value)
        return dict(weighted_production=weighted, diversity=diversity,
                    port=port_bonus, total=weighted + diversity + port_bonus)

    def settlement_score(self, board, color, node):
        score = self.components(board, color, node)['total']
        existing = self.owned_production(board, color)
        if existing:
            return score
        # First pick considers a complementary second pick, discounted because
        # other players may claim it before our second placement.
        combined = Counter(self.map.node_production[node])
        graph = STATIC_GRAPH.subgraph(self.map.land_nodes)
        partners = [n for n in board.board_buildable_ids
                    if n != node and not graph.has_edge(node, n)]
        if partners:
            score += 0.35 * max(self.components(board, color, n, combined)['total']
                                for n in partners)
        return score

    def road_score(self, board, color, edge):
        graph = self.expansion_graph(board, color)
        best = 0
        for endpoint in edge:
            distances = nx.single_source_shortest_path_length(graph, endpoint, cutoff=3)
            for target in board.board_buildable_ids:
                if target not in distances:
                    continue
                # Direct port utility also guides the initial road toward it.
                value = self.components(board, color, target, nearby_ports=False)['total']
                best = max(best, value / (1 + distances[target]))
        return best
