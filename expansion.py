"""Rate roads by new access to legal, productive settlement sites."""
import networkx as nx
from catanatron.models.board import STATIC_GRAPH


def road_scores(board, color, actions, settlement_score):
    graph = STATIC_GRAPH.subgraph(board.map.land_nodes).copy()
    graph.remove_nodes_from([n for n, (owner, _) in board.buildings.items() if owner != color])
    graph.remove_edges_from([edge for edge, owner in board.roads.items() if owner != color])
    for a, b in graph.edges:
        graph[a][b]['cost'] = 0 if board.roads.get((a, b)) == color else 1
    sources = {n for n, (owner, _) in board.buildings.items() if owner == color}
    sources.update(n for edge, owner in board.roads.items() if owner == color for n in edge)
    sources.intersection_update(graph.nodes)
    if not sources:
        return {action: 0 for action in actions}
    before = nx.multi_source_dijkstra_path_length(graph, sources, cutoff=3, weight='cost')
    values = {n: settlement_score(n) for n in board.board_buildable_ids if n in graph}
    scores = {}
    for action in actions:
        a, b = action.value
        if not graph.has_edge(a, b):
            scores[action] = 0
            continue
        graph[a][b]['cost'] = 0
        after = nx.multi_source_dijkstra_path_length(graph, sources, cutoff=2, weight='cost')
        scores[action] = max((value / (1 + after[node]) for node, value in values.items()
                             if node in after and after[node] < before.get(node, float('inf'))),
                            default=0)
        graph[a][b]['cost'] = 1
    return scores
