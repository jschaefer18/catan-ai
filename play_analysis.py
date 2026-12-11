"""Watch every player's decisions and save a readable whole-game transcript."""
import argparse
import json
from pathlib import Path
import sys

from catanatron import Color, Game, RandomPlayer
from catanatron.game import TURNS_LIMIT
from catanatron.models.enums import RESOURCES, DEVELOPMENT_CARDS, CITY, SETTLEMENT
from catanatron.state_functions import (
    get_actual_victory_points, get_visible_victory_points, get_player_freqdeck,
    get_dev_cards_in_hand, get_longest_road_color, get_largest_army,
    get_played_dev_cards, player_key,
)
from catan_ai_player import CatanAIPlayer
from adaptive_player import AdaptiveCatanAIPlayer
from fallback_planning import fallback_plan
from catanatron.players.value import ValueFunctionPlayer
from benchmarks.players.trade_aware_value import TradeAwareValuePlayer


def readable(value):
    if hasattr(value, 'name'):
        return value.name
    if isinstance(value, (tuple, list)):
        return [readable(item) for item in value]
    return value


def action_data(action):
    return dict(player=action.color.name, type=action.action_type.name,
                value=readable(action.value))


def action_text(action):
    value = readable(action.value)
    return action.action_type.name + (f' {value}' if value is not None else '')


def setup_settlement_scores(player, game, actions):
    """Explain each legal opening settlement score for the analyzer transcript."""
    if not isinstance(player, CatanAIPlayer) or not game.state.is_initial_build_phase:
        return []
    scorer = getattr(player, '_opening', None)
    if scorer is None:
        return []
    candidates = []
    for action in actions:
        if action.action_type.name != 'BUILD_SETTLEMENT':
            continue
        components = scorer.components(game.state.board, player.color, action.value)
        score = scorer.settlement_score(game.state.board, player.color, action.value)
        candidates.append(dict(
            node=action.value,
            score=score,
            weighted_production=components['weighted_production'],
            diversity=components['diversity'],
            port=components['port'] + components.get('target_port', 0),
            second_pick_lookahead=score - components['total'],
        ))
    return candidates


def board_context(game, color):
    state, board = game.state, game.state.board
    production = {resource: 0.0 for resource in RESOURCES}
    buildings = {SETTLEMENT: [], CITY: []}
    for node, (owner, kind) in board.buildings.items():
        if owner != color:
            continue
        buildings[kind].append(node)
        for resource, amount in board.map.node_production[node].items():
            production[resource] += amount * (2 if kind == CITY else 1) * 36
    return dict(settlements=sorted(buildings[SETTLEMENT]), cities=sorted(buildings[CITY]),
                production_pips={r: round(v, 3) for r, v in production.items()},
                ports=sorted('3:1' if r is None else f'{r.lower()} 2:1'
                             for r in board.get_player_port_resources(color)),
                reachable_settlement_sites=sorted(board.buildable_node_ids(color)),
                road_pieces_left=state.player_state[f'{player_key(state, color)}_ROADS_AVAILABLE'],
                knights_played=get_played_dev_cards(state, color, 'KNIGHT'))


def planning_context(player, game):
    if not isinstance(player, CatanAIPlayer) or game.state.is_initial_build_phase:
        return None
    goal = player.build_goal(game)
    if goal is not None:
        route = player.expansion_plan(game, goal)
        active = (dict(target=route.target, roads_needed=route.roads_needed,
                       cost=dict(zip(RESOURCES, route.cost))) if route else None)
        return dict(building_goal=dict(zip(RESOURCES, goal)), reason=None, fallback=None,
                    competing_expansion=active)
    context = board_context(game, player.color)
    settlement_reason = ('all five settlement pieces used' if len(context['settlements']) >= 5
                         else 'no reachable settlement site')
    city_reason = ('all four city pieces used' if len(context['cities']) >= 4
                   else 'no settlements available to upgrade')
    plan = fallback_plan(player, game)
    fallback = (dict(kind=plan.kind, cost=dict(zip(RESOURCES, plan.cost)),
                     target=plan.target, roads_needed=plan.roads_needed,
                     next_road=action_data(plan.next_road) if plan.next_road else None)
                if plan else None)
    return dict(building_goal=None, reason=f'{settlement_reason}; {city_reason}', fallback=fallback)


def snapshot(game):
    state = game.state
    return {color.name: dict(
        **board_context(game, color),
        hand=dict(zip(RESOURCES, get_player_freqdeck(state, color))),
        development={card: get_dev_cards_in_hand(state, color, card) for card in DEVELOPMENT_CARDS},
        visible_vp=get_visible_victory_points(state, color),
        actual_vp=get_actual_victory_points(state, color),
        road_length=state.board.road_lengths.get(color, 0),
        longest_road=get_longest_road_color(state) == color,
        largest_army=get_largest_army(state)[0] == color,
    ) for color in state.colors}


def resources(hand):
    return ', '.join(f'{resource.lower()}={count}' for resource, count in hand.items())


def play_analysis(game, emit=print, *, show_options=False, step=False, max_decisions=None):
    """Observe one real decision per tick; never ask a player to decide twice."""
    emit(f'Game seed: {game.seed}')
    emit('Spectator analysis: includes private hands and actual victory points.')
    emit('Actions show what the bots chose; building goals are context, not decision explanations.')
    emit('Seats: ' + ', '.join(f'{p.color.name}={type(p).__name__}' for p in game.state.players))
    board_map = [dict(coordinate=list(coordinate), resource=tile.resource,
                      number=tile.number, nodes=sorted(tile.nodes.values()))
                 for coordinate, tile in sorted(game.state.board.map.land_tiles.items())]
    emit('Board tiles (node IDs locate roads and buildings in the trace):')
    for tile in board_map:
        emit(f'  {tile["coordinate"]}: {tile["resource"] or "DESERT"} {tile["number"]}; nodes={tile["nodes"]}')
    board_ports = [{'resource': r, 'nodes': sorted(nodes)}
                   for r, nodes in game.state.board.map.port_nodes.items()]
    emit('Port access nodes: ' + str(board_ports))
    emit('Production below is nominal dice pips (36 × expected cards per roll), before robber effects.')
    for actor in game.state.players:
        if isinstance(actor, CatanAIPlayer):
            emit(f'{actor.color.name} trading policy: {actor.trading_policy}')
    decisions = []
    stopped = False
    while game.winning_color() is None and game.state.num_turns < TURNS_LIMIT:
        if max_decisions is not None and len(decisions) >= max_decisions:
            stopped = True
            break
        if step:
            try:
                answer = input('Enter: next decision | q: stop > ')
            except EOFError:
                answer = 'q'
            if answer.strip().lower() == 'q':
                stopped = True
                break
        state = game.state
        player = state.current_player()
        before = snapshot(game)
        turn = state.num_turns + 1
        owner = state.colors[state.current_turn_index].name
        phase = 'SETUP' if state.is_initial_build_phase else state.current_prompt.name
        options = list(game.playable_actions)
        planning = planning_context(player, game)
        goal = planning['building_goal'] if planning else None
        # play_tick runs the actual decision, observer hooks, validation, and execution.
        chosen = []
        port_values = []
        winning_lines = []
        discard_bundles = []
        strategy_choices = []
        settlement_scores = []
        def decide_once(actor, current_game, actions):
            settlement_scores.extend(setup_settlement_scores(actor, current_game, actions))
            action = actor.decide(current_game, actions)
            chosen.append(action)
            discard_bundles.append(getattr(actor, '_last_discard_bundle', None))
            winning_lines.append([action_data(a) for a in getattr(actor, '_last_winning_plan', None) or ()])
            strategy_choices.append(dict(
                mode=getattr(actor, '_router_mode', None),
                reason=getattr(actor, '_router_reason', None),
            ))
            port_values.append(actor.port_bonus(current_game, action.value)
                if isinstance(actor, CatanAIPlayer) and action.action_type.name == 'BUILD_SETTLEMENT'
                and not current_game.state.is_initial_build_phase else 0)
            return action
        record = game.play_tick(decide_fn=decide_once)
        after = snapshot(game)
        entry = dict(decision=len(decisions)+1, turn=turn, turn_owner=owner, phase=phase,
                     player_class=type(player).__name__, action=action_data(chosen[0]),
                     strategy_mode=strategy_choices[0]['mode'],
                     strategy_reason=strategy_choices[0]['reason'],
                     resolved_action=action_data(record.action), port_bonus_pips=port_values[0], winning_plan=winning_lines[0], discard_trade_bundle=discard_bundles[0],
                     result=readable(record.result), before=before, after=after,
                     building_goal=goal, planning=planning,
                     settlement_scores=settlement_scores,
                     listed_actions=[action_data(a) for a in options])
        decisions.append(entry)
        emit(f'\n[{entry["decision"]:04d}] Turn {turn} ({owner}) | {phase} | '
             f'{player.color.name} / {type(player).__name__}')
        if entry['strategy_mode']:
            emit(f'  Strategy mode: {entry["strategy_mode"]} — {entry["strategy_reason"]}')
        if settlement_scores:
            selected_node = chosen[0].value if chosen[0].action_type.name == 'BUILD_SETTLEMENT' else None
            best_score = max(candidate['score'] for candidate in settlement_scores)
            ranked_candidates = sorted(
                settlement_scores, key=lambda item: (-item['score'], item['node']))
            shown_candidates = ranked_candidates[:5]
            if (selected_node is not None and
                    all(candidate['node'] != selected_node for candidate in shown_candidates)):
                shown_candidates.append(next(
                    candidate for candidate in ranked_candidates
                    if candidate['node'] == selected_node))
            emit(f'  Top opening settlement candidates ({len(shown_candidates)} shown of '
                 f'{len(settlement_scores)} legal; score = production + diversity + port + pair lookahead):')
            for candidate in shown_candidates:
                selected = candidate['node'] == selected_node
                marker = ' [SELECTED; HIGHEST]' if selected and candidate['score'] == best_score else (
                    ' [SELECTED]' if selected else '')
                emit(f'    Node {candidate["node"]}: {candidate["score"]:.3f} '
                     f'(production {candidate["weighted_production"]:.3f} + '
                     f'diversity {candidate["diversity"]:.3f} + port {candidate["port"]:.3f} + '
                     f'pair lookahead {candidate["second_pick_lookahead"]:.3f}){marker}')
        emit('  Hand before: ' + resources(before[player.color.name]['hand']))
        actor_state = before[player.color.name]
        emit(f'  Buildings: settlements={actor_state["settlements"]}, cities={actor_state["cities"]}; '
             f'reachable sites={actor_state["reachable_settlement_sites"]}')
        emit('  Production pips: ' + resources(actor_state['production_pips']))
        emit(f'  Ports: {actor_state["ports"] or "none"}; Knights played: {actor_state["knights_played"]}; '
             f'road pieces left: {actor_state["road_pieces_left"]}')
        if goal is not None:
            emit('  CatanAI building goal cost: ' + resources(goal))
            active = planning.get('competing_expansion')
            if active:
                emit(f'  Selected expansion instead of city: target={active["target"]}; roads needed={active["roads_needed"]}')
                emit('  Resource target: ' + resources(active['cost']))
        elif planning is not None:
            emit('  CatanAI building goal: none — ' + planning['reason'])
            plan = planning['fallback']
            if plan:
                emit(f'  Fallback: {plan["kind"]}; target={plan["target"]}; roads needed={plan["roads_needed"]}')
                emit('  Resource target: ' + resources(plan['cost']))
            else:
                emit('  Fallback: none — no route within three roads/piece limits and no permitted card purchase')
        if show_options:
            emit(f'  Engine-listed choices ({len(options)}; custom trade offers may be generated):')
            for action in options:
                emit('    ' + action_text(action))
        emit('  Chosen: ' + action_text(chosen[0]))
        bundle = discard_bundles[0]
        if bundle:
            emit(f'  Preserving trade bundle: {bundle["rate"]} {bundle["give"]} -> 1 {bundle["receive"]}, then building goal')
        if winning_lines[0]:
            emit('  Guaranteed winning line: ' + ' -> '.join(
                action_text(a) for a in player._last_winning_plan))
        if port_values[0] > 0:
            emit(f'  Port contribution to site score: {port_values[0]:.2f} dice pips')
        if record.result is not None:
            emit('  Outcome: ' + str(readable(record.result)))
        for color, previous in before.items():
            current = after[color]
            if previous['hand'] != current['hand']:
                delta = ', '.join(f'{r.lower()} {current["hand"][r]-previous["hand"][r]:+d}'
                                  for r in RESOURCES if current['hand'][r] != previous['hand'][r])
                emit(f'  {color} resources: {delta} -> {resources(current["hand"])}')
            for key in ('development', 'visible_vp', 'actual_vp', 'road_length', 'longest_road', 'largest_army',
                        'settlements', 'cities', 'ports', 'knights_played'):
                if previous[key] != current[key]:
                    emit(f'  {color} {key}: {previous[key]} -> {current[key]}')
    winner = game.winning_color()
    status = 'winner' if winner else ('stopped' if stopped else 'turn_limit')
    # Match Game.play's lifecycle when the simulation reaches a terminal boundary.
    if not stopped:
        for observer in game.observers:
            observer.after(game)
    final = snapshot(game)
    emit(f'\nFinished: {status}; winner={winner.name if winner else "none"}; decisions={len(decisions)}')
    for color, values in final.items():
        emit(f'  {color}: {values["actual_vp"]} actual VP, {values["visible_vp"]} visible VP, '
             f'longest route={values["road_length"]}')
    return dict(schema_version=3, seed=game.seed, board_tiles=board_map, board_ports=board_ports, status=status, winner=winner.name if winner else None,
                seats=[dict(color=p.color.name, player_class=type(p).__name__) for p in game.state.players],
                adaptive_modes={p.color.name: dict(
                    turns=dict(p._router_mode_counts), switches=p._router_switches)
                    for p in game.state.players if isinstance(p, AdaptiveCatanAIPlayer)},
                decisions=decisions, final=final)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--seed', type=int, default=42)
    parser.add_argument('--player', choices=('catan-ai', 'adaptive'), default='catan-ai',
                        help='Player used in RED.')
    parser.add_argument('--opponent', choices=('value', 'random', 'catan-ai', 'adaptive', 'trade-aware'), default='value')
    parser.add_argument('--trading-policy', choices=('legacy', 'bank-only', 'generous', 'adaptive'),
                        default=CatanAIPlayer.trading_policy, help='Trading policy for RED only.')
    parser.add_argument('--step', action='store_true', help='Press Enter before each decision; q stops.')
    parser.add_argument('--show-options', action='store_true', help='Print the engine-listed legal choices.')
    parser.add_argument('--max-decisions', type=int, help='Stop after this many decisions.')
    parser.add_argument('--output', type=Path, default=Path(__file__).parent / 'results/game-analysis.txt')
    parser.add_argument('--json', type=Path, help='Also save structured before/after data.')
    args = parser.parse_args()
    if args.max_decisions is not None and args.max_decisions < 1:
        parser.error('--max-decisions must be positive')
    if args.json is not None and args.json.resolve() == args.output.resolve():
        parser.error('--json and --output must be different files')
    if args.step and not sys.stdin.isatty():
        parser.error('--step requires an interactive terminal')
    opponent = {'value': ValueFunctionPlayer, 'random': RandomPlayer, 'catan-ai': CatanAIPlayer,
                'adaptive': AdaptiveCatanAIPlayer, 'trade-aware': TradeAwareValuePlayer}[args.opponent]
    focal = AdaptiveCatanAIPlayer if args.player == 'adaptive' else CatanAIPlayer
    game = Game([focal(Color.RED)] + [opponent(c) for c in
                (Color.BLUE, Color.WHITE, Color.ORANGE)], seed=args.seed)
    red_player = next(p for p in game.state.players if p.color == Color.RED)
    red_player.trading_policy = args.trading_policy
    for expert in getattr(red_player, '_experts', {}).values():
        expert.trading_policy = args.trading_policy
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open('w') as log:
        def emit(line):
            print(line)
            print(line, file=log, flush=True)
        report = play_analysis(game, emit, show_options=args.show_options,
                               step=args.step, max_decisions=args.max_decisions)
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(report, indent=2) + '\n')
    print(f'Transcript saved to {args.output.resolve()}')
    if args.json:
        print(f'Structured data saved to {args.json.resolve()}')


if __name__ == '__main__':
    main()
