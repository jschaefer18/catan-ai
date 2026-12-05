"""Marginal port value from projected production and existing trade rates."""
from collections import Counter

from catanatron.models.enums import CITY, RESOURCES


def best_two_to_one_resource(catan_map, minimum_site_score=0):
    """Choose the 2:1 port whose access sites best match its traded resource."""
    candidates = []
    for resource, nodes in getattr(catan_map, 'port_nodes', {}).items():
        if resource is None or not nodes:
            continue
        best_site = max((
            36 * catan_map.node_production[node].get(resource, 0)
            + 9 * sum(catan_map.node_production[node].values())
            for node in nodes
        ), default=0)
        candidates.append((best_site, resource))
    if not candidates:
        return None
    score, resource = max(candidates)
    return resource if score >= minimum_site_score else None


def port_bonus(board, color, node):
    """Return a conservative bonus in dice pips for a new settlement's port.

    Estimate exportable production as supply above our five-resource average.
    Value only the improvement over rates we already own. This is a relative
    site heuristic, not a forecast of actual trades, opponents, or future dice.
    """
    port_nodes = getattr(board.map, 'port_nodes', {})
    acquired = {r for r, nodes in port_nodes.items() if node in nodes}
    if not acquired:
        return 0.0
    owned = {r for r, nodes in port_nodes.items()
             if any(board.buildings.get(n, (None,))[0] == color for n in nodes)}
    income = Counter()
    for n, (owner, kind) in board.buildings.items():
        if owner == color:
            for resource, amount in board.map.node_production[n].items():
                income[resource] += 36 * amount * (2 if kind == CITY else 1)
    # The settlement itself can add useful export production.
    for resource, amount in board.map.node_production[node].items():
        income[resource] += 36 * amount
    average = sum(income.values()) / len(RESOURCES)

    def rate(resource, ports):
        return 2 if resource in ports else (3 if None in ports else 4)

    value = sum(max(0, income[r]-average) *
                (1/rate(r, owned | acquired) - 1/rate(r, owned)) for r in RESOURCES)
    # A port is a useful addition, not a reason to abandon productive sites.
    return min(4.0, value)
