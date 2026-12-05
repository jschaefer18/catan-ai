"""Paired mixed-opponent comparison of the adaptive router and balanced AI."""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from itertools import combinations, permutations
import json
import math
import os
from pathlib import Path
import random
import statistics

from catanatron import Color, Game, RandomPlayer
from catanatron.game import is_valid_action
from catanatron.players.value import ValueFunctionPlayer
from catanatron.state_functions import (
    get_actual_victory_points, get_largest_army,
)
from adaptive_player import AdaptiveCatanAIPlayer
from catan_ai_player import (
    CatanAIPlayer, CityArmyPlayer, FrontierBuilderPlayer,
    HarborTraderPlayer, RoadBaronPlayer,
)


ROSTER = {
    'Balanced Catan AI': CatanAIPlayer,
    'City and Army': CityArmyPlayer,
    'Harbor Trader': HarborTraderPlayer,
    'Road Baron': RoadBaronPlayer,
    'Frontier Builder': FrontierBuilderPlayer,
    'ValueFunctionPlayer': ValueFunctionPlayer,
    'RandomPlayer': RandomPlayer,
}
COLORS = (Color.RED, Color.BLUE, Color.WHITE, Color.ORANGE)


def build_tasks(seed, repeats):
    tasks = []
    for group_index, group in enumerate(combinations(ROSTER, 4)):
        if 'Balanced Catan AI' not in group:
            continue
        for repeat in range(repeats):
            game_seed = seed + group_index * repeats + repeat
            for order in permutations(group):
                tasks.append((game_seed, group_index, repeat, order))
    return tasks


def play(seed, order, use_adaptive):
    random.seed(seed)
    players, names = [], {}
    for name, color in zip(order, COLORS):
        if name == 'Balanced Catan AI':
            cls = AdaptiveCatanAIPlayer if use_adaptive else CatanAIPlayer
        else:
            cls = ROSTER[name]
        player = cls(color)
        players.append(player)
        names[color] = 'Adaptive Catan AI' if use_adaptive and name == 'Balanced Catan AI' else name
    game = Game(players, seed=seed)
    action_counts = Counter()

    def checked(player, current_game, actions):
        action = player.decide(current_game, actions)
        if not is_valid_action(actions, current_game.state, action):
            raise AssertionError((seed, names[player.color], action))
        action_counts[(player.color, action.action_type.name)] += 1
        return action

    winner = game.play(decide_fn=checked)
    focal_color = next(color for color, name in names.items()
                       if name in ('Balanced Catan AI', 'Adaptive Catan AI'))
    player = next(player for player in players if player.color == focal_color)
    army_owner, _ = get_largest_army(game.state)
    actions = Counter({
        action: amount for (color, action), amount in action_counts.items()
        if color == focal_color
    })
    return dict(
        seat=game.state.colors.index(focal_color),
        win=winner == focal_color,
        winner=names.get(winner),
        vp=get_actual_victory_points(game.state, focal_color),
        largest_army=army_owner == focal_color,
        longest_road=game.state.board.road_color == focal_color,
        road_length=game.state.board.road_lengths.get(focal_color, 0),
        turn_limit=winner is None,
        actions=dict(actions),
        modes=dict(getattr(player, '_router_mode_counts', {})),
        mode_switches=getattr(player, '_router_switches', 0),
    )


def run_pair(task):
    seed, group_index, repeat, order = task
    before = play(seed, order, False)
    after = play(seed, order, True)
    return dict(seed=seed, lineup_id=f'{group_index}:{repeat}',
                lineup=list(order), before=before, after=after)


def clustered_interval(records, metric):
    blocks = {}
    for record in records:
        before, after = record['before'][metric], record['after'][metric]
        blocks.setdefault(record['lineup_id'], []).append(after - before)
    means = [statistics.mean(values) for values in blocks.values()]
    mean = statistics.mean(means)
    se = statistics.stdev(means) / math.sqrt(len(means)) if len(means) > 1 else 0
    return mean, [mean - 1.96 * se, mean + 1.96 * se], len(blocks)


def summarize(records):
    n = len(records)
    before_wins = sum(r['before']['win'] for r in records)
    after_wins = sum(r['after']['win'] for r in records)
    after_only = sum(r['after']['win'] and not r['before']['win'] for r in records)
    before_only = sum(r['before']['win'] and not r['after']['win'] for r in records)
    win_change, win_interval, blocks = clustered_interval(records, 'win')
    vp_change, vp_interval, _ = clustered_interval(records, 'vp')
    before_actions, after_actions, modes = Counter(), Counter(), Counter()
    for record in records:
        before_actions.update(record['before']['actions'])
        after_actions.update(record['after']['actions'])
        modes.update(record['after']['modes'])
    seats = Counter(str(r['after']['seat']) for r in records)
    return dict(
        games=n, independent_lineup_board_blocks=blocks,
        before_wins=before_wins, adaptive_wins=after_wins,
        before_win_rate=before_wins / n, adaptive_win_rate=after_wins / n,
        adaptive_only_wins=after_only, balanced_only_wins=before_only,
        paired_win_rate_change=win_change, paired_win_rate_change_95=win_interval,
        before_average_vp=sum(r['before']['vp'] for r in records) / n,
        adaptive_average_vp=sum(r['after']['vp'] for r in records) / n,
        paired_average_vp_change=vp_change, paired_average_vp_change_95=vp_interval,
        balanced_largest_army=sum(r['before']['largest_army'] for r in records),
        adaptive_largest_army=sum(r['after']['largest_army'] for r in records),
        balanced_longest_road=sum(r['before']['longest_road'] for r in records),
        adaptive_longest_road=sum(r['after']['longest_road'] for r in records),
        average_adaptive_road_length=sum(r['after']['road_length'] for r in records) / n,
        mode_turn_counts=dict(modes),
        mean_mode_switches=sum(r['after']['mode_switches'] for r in records) / n,
        balanced_actions=dict(before_actions), adaptive_actions=dict(after_actions),
        adaptive_seats=dict(seats),
        turn_limits_before=sum(r['before']['turn_limit'] for r in records),
        turn_limits_after=sum(r['after']['turn_limit'] for r in records),
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repeats', type=int, default=2,
                        help='board seeds for each opponent lineup (default: 2)')
    parser.add_argument('--seed', type=int, default=30000)
    parser.add_argument('--workers', type=int, default=min(4, os.cpu_count() or 1))
    parser.add_argument('--output', type=Path,
                        default=Path('results/adaptive-comparison.json'))
    args = parser.parse_args()
    if args.repeats < 1 or args.workers < 1:
        parser.error('repeats and workers must be positive')
    tasks = build_tasks(args.seed, args.repeats)
    records = []
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        for index, record in enumerate(pool.map(run_pair, tasks), 1):
            records.append(record)
            if index % 100 == 0 or index == len(tasks):
                print(f'{index}/{len(tasks)} paired games complete', flush=True)
    summary = summarize(records)
    report = dict(metadata=dict(
        seed=args.seed, repeats=args.repeats, paired_games=len(records),
        opponent_roster=list(ROSTER), focal_seats='All four seats, balanced by input permutations.',
        comparison='Balanced Catan AI and Adaptive Catan AI replace one another in the same lineups, seeds, and input orders.',
        python_hash_seed=os.environ.get('PYTHONHASH_SEED'),
    ), summary=summary, records=records)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(summary, indent=2))


if __name__ == '__main__':
    main()
