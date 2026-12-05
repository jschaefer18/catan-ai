"""Resource plans when no settlement or city is immediately reachable."""
from dataclasses import dataclass

import networkx as nx
from catanatron.models.board import STATIC_GRAPH
from catanatron.models.decks import DEVELOPMENT_CARD_COST_FREQDECK
from catanatron.models.enums import Action, ActionType, SETTLEMENT
from catanatron.state_functions import get_dev_cards_in_hand, player_key


@dataclass(frozen=True)
class ResourcePlan:
    kind: str
    cost: tuple
    target: int | None = None
    roads_needed: int = 0
    next_road: Action | None = None


def fallback_plan(player, game, site_filter=None):
    """Prefer a productive settlement within three new roads, then a dev card.

    Reserve the entire road-plus-settlement cost, not just the first road.
    Recompute after each action so cuts and new reachable sites cannot leave
    a stale path. Only use our resources and public board/piece information.
    """
    state, color = game.state, player.color
    board = state.board
    pieces = state.player_state[f'{player_key(state, color)}_ROADS_AVAILABLE']
    if len(state.buildings_by_color[color][SETTLEMENT]) < 5 and pieces:
        graph = STATIC_GRAPH.subgraph(board.map.land_nodes).copy()
        graph.remove_nodes_from([n for n, (owner, _) in board.buildings.items() if owner != color])
        graph.remove_edges_from([e for e, owner in board.roads.items() if owner != color])
        for a, b in graph.edges:
            graph[a][b]['cost'] = 0 if board.roads.get((a, b)) == color else 1
        sources = {n for n, (owner, _) in board.buildings.items() if owner == color}
        sources.update(n for e, owner in board.roads.items() if owner == color for n in e)
        sources.intersection_update(graph.nodes)
        candidates = []
        if sources:
            distances, paths = nx.multi_source_dijkstra(graph, sorted(sources),
                                                       cutoff=min(3, pieces), weight='cost')
            legal = {tuple(sorted(e)) for e in board.buildable_edges(color)}
            for target in sorted(board.board_buildable_ids):
                if site_filter is not None and not site_filter(target):
                    continue
                distance = distances.get(target, 0)
                if distance < 1:
                    continue
                edges = [tuple(sorted((a, b))) for a, b in zip(paths[target], paths[target][1:])
                         if board.roads.get((a, b)) != color]
                if not edges or edges[0] not in legal:
                    continue
                value = player.settlement_score(game, target)
                if value > 0:
                    candidates.append((value / (distance + 1), -distance, -target, edges[0]))
        if candidates:
            _, negative_distance, negative_target, edge = max(candidates)
            distance, target = -negative_distance, -negative_target
            return ResourcePlan('expand_to_settlement', (distance+1, distance+1, 1, 1, 0),
                                target, distance, Action(color, ActionType.BUILD_ROAD, edge))
    # The size of the remaining deck is public; never inspect its card order.
    playable_cards = (get_dev_cards_in_hand(state, color) -
                      get_dev_cards_in_hand(state, color, 'VICTORY_POINT'))
    if len(state.development_listdeck) and playable_cards < 2:
        return ResourcePlan('development_card', tuple(DEVELOPMENT_CARD_COST_FREQDECK))
    return None
