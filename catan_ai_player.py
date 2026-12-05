from collections import Counter
from catanatron import Player
from catanatron.models.enums import Action, ActionType, CITY, SETTLEMENT, ORE, WOOD, BRICK, SHEEP, WHEAT, RESOURCES
from catanatron.models.decks import CITY_COST_FREQDECK
from catanatron.models.map import number_probability
from catanatron.state_functions import get_visible_victory_points, player_num_resource_cards
from opening import OpeningScorer
from expansion import road_scores
from development import choose_development, choose_purchase
from discarding import choose_discard
from fallback_planning import fallback_plan
from trading import choose_trade as choose_strategic_trade, choose_response, observe_trade
from strategic_planning import bottleneck_bonus, expansion_plan, protect_purchase
from ports import port_bonus, best_two_to_one_resource
from endgame import winning_build_plan
from building_goals import choose_goal_cost, close_to_goal
from longest_road import score_roads, choose_race_road, road_context
from catanatron.state_functions import get_actual_victory_points


class HarborOpeningScorer(OpeningScorer):
    """Opening scores that value a productive 2:1 port for one resource."""

    def __init__(self, catan_map, focus_resource, resource_multiplier, port_bonus_pips):
        multipliers = {focus_resource: resource_multiplier} if focus_resource else {}
        super().__init__(catan_map, resource_multipliers=multipliers)
        self.focus_resource = focus_resource
        self.port_bonus_pips = port_bonus_pips

    def components(self, board, color, node, existing=None, nearby_ports=True):
        result = super().components(board, color, node, existing, nearby_ports)
        port_nodes = self.map.port_nodes.get(self.focus_resource, ())
        already_owned = any(board.buildings.get(port, (None,))[0] == color
                            for port in port_nodes)
        if self.focus_resource and not already_owned and node in port_nodes:
            result['target_port'] = self.port_bonus_pips / 36
            result['total'] += result['target_port']
        return result


class CatanAIPlayer(Player):
    """Choose productive locations with complementary resources."""

    # Selected on fresh-seed validation; see docs/DEVELOPMENT_REPORT.md.
    development_purchase = 'eager'
    monopoly_minimum = 4
    # Broader goal policies regressed; see docs/BUILDING_GOALS_REPORT.md.
    goal_policy = 'conservative'
    protect_close_goal = False
    expand_with_open_site = False
    road_race_gap = 2
    trading_policy = 'adaptive'
    # Keep bottleneck-aware site valuation; leave the unsuccessful planning
    # and purchase-protection experiment disabled by default.
    bottleneck_settlements = True
    port_aware_expansion = True
    endgame_finisher = True
    trade_aware_discards = True
    strategic_planning = False

    def before(self, game):
        self._last_winning_plan = None
        self._building_trade = None
        self._rejected_offers = 0
        self._trade_pause_until = -1
        self._pending_trade = None
        self._trade_turn = None
        self._offers = set()
        self._opening = self.opening_scorer(game)

    def opening_scorer(self, game):
        """Build the starting-placement scorer for this player's strategy."""
        return OpeningScorer(game.state.board.map)

    def step(self, game, action):
        observe_trade(self, game, action)
        if self.strategic_planning and action.color == self.color:
            if action.action_type in (ActionType.MARITIME_TRADE, ActionType.CONFIRM_TRADE):
                goal = self.resource_goal(game)
                self._building_trade = (game.state.num_turns, tuple(goal)) if goal else None
            elif action.action_type in (ActionType.BUILD_SETTLEMENT, ActionType.BUILD_CITY, ActionType.BUILD_ROAD):
                self._building_trade = None

    def build_goal(self, game):
        """Choose the building goal used by trades and resource-gaining cards."""
        return choose_goal_cost(self, game)

    def resource_goal(self, game):
        goal = self.build_goal(game)
        route = self.expansion_plan(game, goal)
        if route is not None:
            return list(route.cost)
        if goal is not None:
            return goal
        plan = fallback_plan(self, game)
        return list(plan.cost) if plan is not None else None

    def expansion_plan(self, game, goal=None):
        return expansion_plan(self, game, self.build_goal(game) if goal is None else goal)

    def protect_purchase(self, game, goal):
        return protect_purchase(self, game, goal)

    def choose_fallback(self, game, actions):
        plan = fallback_plan(self, game)
        if plan is None:
            return None
        if plan.next_road is not None and plan.next_road in actions:
            return plan.next_road
        if plan.kind == 'development_card':
            purchase = choose_purchase(self, game, actions, None)
            if purchase is not None:
                return purchase
        return self.choose_trade(game, actions, plan.cost)

    def choose_trade(self, game, actions, goal):
        if self.trading_policy != 'legacy':
            return choose_strategic_trade(self, game, actions, goal)
        hand = [player_num_resource_cards(game.state, self.color, r) for r in RESOURCES]
        missing = [max(cost - have, 0) for cost, have in zip(goal, hand)]
        if not any(missing):
            return None
        turn = (game.id, game.state.num_turns)
        if getattr(self, '_trade_turn', None) != turn:
            self._trade_turn, self._offers = turn, set()
        # At most two different offers per turn, using only surplus cards.
        # Offers are generated explicitly: the engine does not list them.
        if len(self._offers) < 2:
            for amount in (1, 2):
                for receive, shortage in enumerate(missing):
                    if not shortage:
                        continue
                    for give in range(len(RESOURCES)):
                        if hand[give] - goal[give] < amount:
                            continue
                        offering, asking = [0] * 5, [0] * 5
                        offering[give], asking[receive] = amount, 1
                        value = tuple(offering + asking)
                        if value not in self._offers:
                            self._offers.add(value)
                            return Action(self.color, ActionType.OFFER_TRADE, value)
        candidates = []
        for action in actions:
            if action.action_type != ActionType.MARITIME_TRADE:
                continue
            after = hand.copy()
            for resource in action.value[:4]:
                if resource is not None:
                    after[RESOURCES.index(resource)] -= 1
            after[RESOURCES.index(action.value[4])] += 1
            # Never spend a reserved card or create a new shortage.
            if any(have < min(hand[i], goal[i]) for i, have in enumerate(after)):
                continue
            deficit = sum(max(cost - have, 0) for cost, have in zip(goal, after))
            if deficit < sum(missing):
                candidates.append((deficit, -sum(after), action))
        return min(candidates, key=lambda item: item[:2])[2] if candidates else None

    def robber_score(self, game, action):
        """Score public production denied; weights are initial heuristic choices."""
        state = game.state
        board = state.board
        coordinate, victim = action.value
        tile = board.map.land_tiles[coordinate]
        probability = number_probability(tile.number) if tile.resource else 0
        points = {color: get_visible_victory_points(state, color)
                  for color in state.colors}
        leaders = set()
        for color in state.colors:
            if color == self.color:
                continue
            others = [vp for other, vp in points.items() if other != color]
            if (points[color] >= max(others) + 2
                    or points[color] >= game.vps_to_win - 1):
                leaders.add(color)

        blocked = Counter()
        for node in tile.nodes.values():
            building = board.buildings.get(node)
            if building:
                color, kind = building
                blocked[color] += probability * (2 if kind == CITY else 1)
        # A leader's production has triple weight. Strong self-blocking penalty
        # keeps the AI from sacrificing its own best tile for a small gain.
        score = sum(amount * (3 if color in leaders else 1)
                    for color, amount in blocked.items() if color != self.color)
        score -= 4 * blocked[self.color]
        # Small shared-tile bonus; expected production remains the main signal.
        score += sum(amount > 0 for color, amount in blocked.items()
                     if color != self.color) / 36

        # Resource control means share of occupied, probability-weighted output,
        # not share of all map hexes. Never reward blocking our own supply.
        if tile.resource in (ORE, BRICK) and probability >= 3 / 36 and not blocked[self.color]:
            own = total = 0
            for node, (color, kind) in board.buildings.items():
                output = board.map.node_production[node][tile.resource] * (2 if kind == CITY else 1)
                total += output
                if color == self.color:
                    own += output
            if total and own / total >= 2 / 3:
                score += sum(amount for color, amount in blocked.items()
                             if color != self.color)
        if victim is not None:
            score += 1 / 36
            if victim in leaders:
                score += 1 / 36
        return score

    def settlement_score(self, game, node_id):
        board = game.state.board
        production = board.map.node_production[node_id]
        existing = Counter()
        for node, (color, _) in board.buildings.items():
            if color == self.color:
                existing.update(board.map.node_production[node])
        # Each new resource type is worth one dice pip (1/36 expected cards).
        new_resources = sum(value > 0 and existing[resource] == 0
                            for resource, value in production.items())
        bonus = bottleneck_bonus(board, self.color, node_id) if self.bottleneck_settlements else 0
        port = self.port_bonus(game, node_id)
        return sum(production.values()) + (new_resources + bonus + port) / 36

    def port_bonus(self, game, node_id):
        return port_bonus(game.state.board, self.color, node_id) if self.port_aware_expansion else 0

    def score_roads(self, game, actions, free=False):
        expansion = road_scores(game.state.board, self.color, actions,
                                lambda n: self.settlement_score(game, n))
        return score_roads(self, game, actions, expansion, free)

    def winning_plan(self, game, actions):
        return winning_build_plan(self, game, actions) if self.endgame_finisher else None

    def decide(self, game, playable_actions):
        self._last_discard_bundle = None
        self._last_winning_plan = None
        if self.trading_policy != 'legacy' and any(a.action_type == ActionType.REJECT_TRADE for a in playable_actions):
            return choose_response(self, game, playable_actions, self.resource_goal(game))
        discard = choose_discard(self, game, playable_actions)
        if discard is not None:
            return discard
        if getattr(game.state, 'is_initial_build_phase', False):
            scorer = self._opening
            if playable_actions[0].action_type == ActionType.BUILD_SETTLEMENT:
                return max(playable_actions, key=lambda a: scorer.settlement_score(
                    game.state.board, self.color, a.value))
            if playable_actions[0].action_type == ActionType.BUILD_ROAD:
                return max(playable_actions, key=lambda a: scorer.road_score(
                    game.state.board, self.color, a.value))
        robber_actions = [a for a in playable_actions if a.action_type == ActionType.MOVE_ROBBER]
        if robber_actions:
            return max(robber_actions, key=lambda a: self.robber_score(game, a))
        finish = self.winning_plan(game, playable_actions)
        if finish is not None:
            self._last_winning_plan = finish.actions
            return finish.actions[0]
        # Take a reachable winning award before a building or development card
        # spends resources needed for its road sequence.
        roads = [a for a in playable_actions if a.action_type == ActionType.BUILD_ROAD]
        if (roads and getattr(game.state.board, 'road_lengths', {}).get(self.color, 0) >= 2
                and game.state.board.road_color != self.color
                and any(a.action_type == ActionType.END_TURN for a in playable_actions)
                and get_actual_victory_points(game.state, self.color) + 2 >= game.vps_to_win):
            expansion = road_scores(game.state.board, self.color, roads,
                                    lambda n: self.settlement_score(game, n))
            road = choose_race_road(self, game, roads, self.build_goal(game), expansion)
            if road is not None:
                # Only promote a funded capture, not a speculative extension.
                context = road_context(self, game, roads)
                if context and context[2][road].takes_award:
                    return road
        development = choose_development(self, game, playable_actions)
        if development is not None:
            return development
        roll = next((a for a in playable_actions if a.action_type == ActionType.ROLL), None)
        if roll is not None:
            return roll
        confirmations = [a for a in playable_actions if a.action_type == ActionType.CONFIRM_TRADE]
        if confirmations:
            if self.trading_policy != 'legacy':
                safe = [a for a in confirmations if get_visible_victory_points(game.state, a.value[-1]) < game.vps_to_win-2]
                if not safe:
                    return next(a for a in playable_actions if a.action_type == ActionType.CANCEL_TRADE)
                confirmations = safe
            # Offer already preserves our goal. Prefer helping the lowest-VP accepter.
            return min(confirmations, key=lambda a: get_visible_victory_points(game.state, a.value[-1]))
        # Trades are possible only in our normal post-roll turn. Keep forced
        # decisions (setup, discards, responses, free roads) on their own path.
        normal_turn = any(a.action_type == ActionType.END_TURN for a in playable_actions)
        goal = self.build_goal(game) if normal_turn else None
        route = self.expansion_plan(game, goal) if normal_turn else None
        if route is not None:
            if route.next_road in playable_actions:
                return route.next_road
            trade = self.choose_trade(game, playable_actions, route.cost)
            return trade if trade is not None else next(a for a in playable_actions if a.action_type == ActionType.END_TURN)
        buildings = (ActionType.BUILD_CITY, ActionType.BUILD_SETTLEMENT) if goal == CITY_COST_FREQDECK else (
            ActionType.BUILD_SETTLEMENT, ActionType.BUILD_CITY)
        for action_type in (*buildings, ActionType.BUILD_ROAD, ActionType.BUY_DEVELOPMENT_CARD):
            if normal_turn and action_type == ActionType.BUILD_ROAD:
                roads = [a for a in playable_actions if a.action_type == ActionType.BUILD_ROAD]
                if roads and getattr(game.state.board, 'road_lengths', {}).get(self.color, 0) >= 2:
                    expansion = road_scores(game.state.board, self.color, roads,
                                            lambda n: self.settlement_score(game, n))
                    road = choose_race_road(self, game, roads, goal, expansion)
                    if road is not None:
                        return road
            if normal_turn and goal is None and action_type == ActionType.BUILD_ROAD:
                fallback = self.choose_fallback(game, playable_actions)
                if fallback is not None:
                    return fallback
                return next(a for a in playable_actions if a.action_type == ActionType.END_TURN)
            if normal_turn and goal is not None and action_type == ActionType.BUILD_ROAD:
                can_buy_card = any(a.action_type == ActionType.BUY_DEVELOPMENT_CARD for a in playable_actions)
                save_for_building = can_buy_card and close_to_goal(self, game, goal)
                purchase = None if save_for_building else choose_purchase(
                    self, game, playable_actions, goal)
                if purchase is not None:
                    return purchase
                trade = self.choose_trade(game, playable_actions, goal)
                if trade is not None:
                    return trade
                # A city goal reserves ore/wheat, so surplus wood/brick can
                # expand our network. A reachable settlement reserves both.
                if goal == CITY_COST_FREQDECK and (self.expand_with_open_site or not
                        game.state.board.buildable_node_ids(self.color)):
                    roads = [a for a in playable_actions if a.action_type == ActionType.BUILD_ROAD]
                    scores = self.score_roads(game, roads) if roads else {}
                    if scores and max(scores.values()) > 0:
                        return max(roads, key=scores.get)
                # Save resources rather than spend reserved cards on unrelated
                # roads/dev cards while waiting to finish the chosen building.
                return next(a for a in playable_actions if a.action_type == ActionType.END_TURN)
            candidates = [a for a in playable_actions if a.action_type == action_type]
            if not candidates:
                continue
            if action_type == ActionType.BUILD_SETTLEMENT:
                return max(candidates, key=lambda a: self.settlement_score(game, a.value))
            if action_type == ActionType.BUILD_CITY:
                return max(candidates, key=lambda a: sum(
                    game.state.board.map.node_production[a.value].values()))
            if action_type == ActionType.BUILD_ROAD:
                scores = self.score_roads(game, candidates, free=not normal_turn)
                best = max(candidates, key=scores.get)
                if not normal_turn or scores[best] > 0:
                    return best
                # Optional roads with no expansion benefit can wait; forced
                # free-road decisions still return a legal action above.
                continue
            return candidates[0]
        if normal_turn:
            return next(a for a in playable_actions if a.action_type == ActionType.END_TURN)
        return playable_actions[0]


class RoadBaronPlayer(CatanAIPlayer):
    """A road focused rival that enters Longest Road races from farther away."""

    LABEL = "Road Baron"
    road_race_gap = 99
    road_race_min_income = 0
    goal_policy = 'expansion'
    expand_with_open_site = True

    def opening_scorer(self, game):
        # A road race needs both ingredients; seed the network with wood and brick.
        return OpeningScorer(game.state.board.map,
                             resource_multipliers={WOOD: 1.75, BRICK: 1.75})


class FrontierBuilderPlayer(CatanAIPlayer):
    """A settlement focused rival that values new sites and production diversity."""

    LABEL = "Frontier Builder"
    goal_policy = 'expansion'
    expand_with_open_site = True

    def opening_scorer(self, game):
        # Keep enough wood/brick income to turn its settlement-first plan into roads.
        return OpeningScorer(game.state.board.map,
                             resource_multipliers={WOOD: 2.5, BRICK: 1.75})


class CityArmyPlayer(CatanAIPlayer):
    """Favor city production and the ore/wheat/sheep engine for Largest Army."""

    LABEL = "City and Army"
    goal_policy = 'city_army'
    city_goal_multiplier = 1.2
    city_min_settlements = 3
    city_min_production_pips = 5
    opening_resource_multipliers = {ORE: 1.15, WHEAT: 1.2, SHEEP: 0.95}

    def opening_scorer(self, game):
        # Cities need ore and wheat; sheep also supports development cards.
        return OpeningScorer(game.state.board.map,
                             resource_multipliers=self.opening_resource_multipliers)


class HarborTraderPlayer(CatanAIPlayer):
    """Build production around a matching 2:1 port and trade that surplus."""

    LABEL = "Harbor Trader"
    harbor_focus_multiplier = 1.0
    harbor_target_bonus_pips = 4
    harbor_minimum_site_score = 5

    def opening_scorer(self, game):
        self._harbor_resource = best_two_to_one_resource(
            game.state.board.map, self.harbor_minimum_site_score)
        return HarborOpeningScorer(game.state.board.map, self._harbor_resource,
                                   self.harbor_focus_multiplier,
                                   self.harbor_target_bonus_pips)

    def port_bonus(self, game, node_id):
        score = super().port_bonus(game, node_id)
        resource = getattr(self, '_harbor_resource', None)
        if resource is None:
            return score
        board = game.state.board
        nodes = board.map.port_nodes.get(resource, ())
        already_owned = any(board.buildings.get(node, (None,))[0] == self.color
                            for node in nodes)
        if not already_owned and node_id in nodes:
            score += self.harbor_target_bonus_pips
        return score
