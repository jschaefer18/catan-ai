"""Situation-based router that delegates turns to the existing Catan AI models."""
from collections import Counter

from catanatron.models.enums import ActionType, CITY, KNIGHT, RESOURCES, SETTLEMENT
from catanatron.state_functions import (
    get_actual_victory_points, get_dev_cards_in_hand, get_largest_army,
    get_played_dev_cards, get_player_freqdeck, player_key,
)

from building_goals import available_targets
from catan_ai_player import (
    CatanAIPlayer, CityArmyPlayer, FrontierBuilderPlayer,
    HarborTraderPlayer, RoadBaronPlayer,
)
from catanatron.models.decks import CITY_COST_FREQDECK
from fallback_planning import fallback_plan
from longest_road import road_context
from ports import best_two_to_one_resource


class AdaptiveCatanAIPlayer(CatanAIPlayer):
    """Select the best-fitting existing strategy profile at each turn boundary.

    Every expert stays synchronized with the game, including trade observations.
    Mode switches happen at the start of a normal turn and use public game state.
    Shared opening, discard, robber, trading, and endgame behavior remains intact
    within the selected expert.
    """

    LABEL = 'Adaptive Catan AI'

    EXPERTS = {
        'balanced': CatanAIPlayer,
        'city_army': CityArmyPlayer,
        'harbor_trader': HarborTraderPlayer,
        'road_baron': RoadBaronPlayer,
        'frontier_builder': FrontierBuilderPlayer,
    }

    def before(self, game):
        super().before(game)
        self._experts = {name: player_class(self.color)
                         for name, player_class in self.EXPERTS.items()}
        for expert in self._experts.values():
            expert.before(game)
        self._router_mode = 'balanced'
        self._router_reason = 'Default profile until the first normal turn.'
        self._router_evaluated_turn = None
        self._router_mode_counts = Counter()
        self._router_switches = 0

    def step(self, game, action):
        super().step(game, action)
        for expert in getattr(self, '_experts', {}).values():
            expert.step(game, action)

    def build_goal(self, game):
        expert = getattr(self, '_experts', {}).get(self._router_mode)
        return expert.build_goal(game) if expert else super().build_goal(game)

    def expansion_plan(self, game, goal=None):
        expert = getattr(self, '_experts', {}).get(self._router_mode)
        if expert:
            return expert.expansion_plan(game, goal)
        return super().expansion_plan(game, goal)

    def port_bonus(self, game, node_id):
        expert = getattr(self, '_experts', {}).get(self._router_mode)
        if expert:
            return expert.port_bonus(game, node_id)
        return super().port_bonus(game, node_id)

    def _production(self, game):
        income = Counter()
        for node, (owner, kind) in game.state.board.buildings.items():
            if owner == self.color:
                multiplier = 2 if kind == CITY else 1
                for resource, amount in game.state.board.map.node_production[node].items():
                    income[resource] += 36 * amount * multiplier
        return income

    def _road_opportunity(self, game, actions):
        roads = [a for a in actions if a.action_type == ActionType.BUILD_ROAD]
        expert = self._experts['road_baron']
        context = road_context(expert, game, roads)
        if context is None:
            return False
        own, target, plans = context
        board = game.state.board
        best_length = max((plan.length for plan in plans.values()), default=own)
        if board.road_color == self.color:
            rival = max((length for color, length in board.road_lengths.items()
                         if color != self.color), default=0)
            return rival >= own - 2 and best_length > own
        # Route into the road specialist when a legal one- or two-road plan
        # brings the award within two more roads, not only on an instant grab.
        return target - best_length <= 2

    def _army_opportunity(self, game, actions):
        state = game.state
        own_knights = get_played_dev_cards(state, self.color, KNIGHT)
        owner, largest_size = get_largest_army(state)
        if owner == self.color:
            rival_size = max((get_played_dev_cards(state, color, KNIGHT)
                              for color in state.colors if color != self.color), default=0)
            if rival_size < own_knights - 2:
                return False
            target = own_knights + 1
        else:
            target = max(3, largest_size + 1 if owner is not None else 3)
        gap = max(0, target - own_knights)
        if gap > 2:
            return False

        can_play_knight = any(a.action_type == ActionType.PLAY_KNIGHT_CARD for a in actions)
        knights_in_hand = get_dev_cards_in_hand(state, self.color, KNIGHT)
        can_buy_knight = (
            any(a.action_type == ActionType.BUY_DEVELOPMENT_CARD for a in actions)
            and KNIGHT in state.development_listdeck
        )
        available_knights = knights_in_hand + int(can_buy_knight)
        return (can_play_knight and own_knights + 1 >= target) or (
            available_knights > 0 and available_knights >= gap
        )

    def _city_opportunity(self, game):
        state = game.state
        settlements = state.buildings_by_color[self.color][SETTLEMENT]
        if len(settlements) < 3 or len(state.buildings_by_color[self.color][CITY]) >= 4:
            return False
        targets = available_targets(self._experts['city_army'], game)
        city_sites = targets.get(CITY, ())
        if not city_sites:
            return False
        board = state.board
        best_site_pips = max(36 * sum(board.map.node_production[node].values())
                             for node in city_sites)
        hand = get_player_freqdeck(state, self.color)
        city_missing = sum(max(0, cost-have) for cost, have in
                           zip(CITY_COST_FREQDECK, hand))
        return best_site_pips >= 5 and city_missing <= 4

    def _harbor_opportunity(self, game):
        state, board = game.state, game.state.board
        expert = self._experts['harbor_trader']
        focus = getattr(expert, '_harbor_resource', None)
        if focus is None or focus in board.get_player_port_resources(self.color):
            return False
        if len(state.buildings_by_color[self.color][SETTLEMENT]) >= 5:
            return False
        income = self._production(game)
        focus_pips = income[focus]
        average_pips = sum(income.values()) / len(RESOURCES)
        if focus_pips < 6 or focus_pips <= average_pips:
            return False
        sites = set(board.map.port_nodes.get(focus, ()))
        if sites.intersection(board.buildable_node_ids(self.color)):
            return True
        plan = fallback_plan(expert, game, site_filter=lambda node: node in sites)
        return bool(plan and plan.kind == 'expand_to_settlement' and plan.roads_needed <= 2)

    def _expansion_opportunity(self, game):
        state, board = game.state, game.state.board
        settlements = state.buildings_by_color[self.color][SETTLEMENT]
        if len(settlements) >= 3:
            return False
        expert = self._experts['frontier_builder']
        targets = available_targets(expert, game)
        settlement_sites = targets.get(SETTLEMENT, ())
        if not settlement_sites:
            return False
        best_site_pips = max(36 * sum(board.map.node_production[node].values())
                             for node in settlement_sites)
        if best_site_pips < 5:
            return False
        reachable = board.buildable_node_ids(self.color)
        if reachable:
            return True
        plan = fallback_plan(expert, game)
        return bool(plan and plan.kind == 'expand_to_settlement'
                    and plan.roads_needed <= 3)

    def select_strategy(self, game, actions):
        """Return (expert key, plain-language reason) using visible state only."""
        if get_actual_victory_points(game.state, self.color) >= game.vps_to_win - 2:
            return 'balanced', 'Near the win; keep the balanced endgame priorities.'
        if self._road_opportunity(game, actions):
            return 'road_baron', 'A close Longest Road race can be advanced or defended with the current road plan.'
        if self._army_opportunity(game, actions):
            return 'city_army', 'A Knight can claim or defend Largest Army, or the next Knight is within reach.'
        if self._city_opportunity(game):
            return 'city_army', 'A productive city is the best reachable building goal.'
        if self._expansion_opportunity(game):
            return 'frontier_builder', 'A productive settlement site is reachable while the network is still growing.'
        if self._harbor_opportunity(game):
            return 'harbor_trader', 'A productive surplus resource and nearby matching port make port trading worthwhile.'
        return 'balanced', 'No specialist opportunity currently clears its public-state threshold.'

    def decide(self, game, playable_actions):
        if not hasattr(self, '_experts'):
            self.before(game)
        normal_turn = any(a.action_type == ActionType.END_TURN for a in playable_actions)
        if normal_turn and self._router_evaluated_turn != game.state.num_turns:
            previous = self._router_mode
            self._router_mode, self._router_reason = self.select_strategy(game, playable_actions)
            if previous != self._router_mode:
                self._router_switches += 1
            self._router_mode_counts[self._router_mode] += 1
            self._router_evaluated_turn = game.state.num_turns
        # Keep the selected public-state profile in the saved game document so
        # the web client can explain the adaptive model's current choice.
        player_state_key = player_key(game.state, self.color)
        game.state.player_state[f"{player_state_key}_ADAPTIVE_PROFILE"] = self._router_mode
        game.state.player_state[f"{player_state_key}_ADAPTIVE_REASON"] = self._router_reason
        expert = self._experts[self._router_mode]
        action = expert.decide(game, playable_actions)
        self._last_discard_bundle = getattr(expert, '_last_discard_bundle', None)
        self._last_winning_plan = getattr(expert, '_last_winning_plan', None)
        return action
