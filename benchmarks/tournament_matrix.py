"""Seat-balanced full-roster tournament across Catan AI and reference players."""
import argparse
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from itertools import combinations, permutations
import json
import math
import os
from pathlib import Path

from catanatron import Color, Game, RandomPlayer
from catanatron.game import is_valid_action
from catanatron.players.value import ValueFunctionPlayer
from catanatron.state_functions import (
    get_actual_victory_points, get_largest_army,
)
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


def wilson_interval(wins, games, z=1.96):
    if not games:
        return [None, None]
    p = wins / games
    denom = 1 + z * z / games
    center = (p + z * z / (2 * games)) / denom
    margin = z * math.sqrt(p * (1 - p) / games + z * z / (4 * games * games)) / denom
    return [max(0.0, center - margin), min(1.0, center + margin)]


def run_one(task):
    seed, names = task
    players = [ROSTER[name](color) for name, color in zip(names, COLORS)]
    labels = {player.color: name for player, name in zip(players, names)}
    game = Game(players, seed=seed)
    seat_by_name = {
        labels[color]: seat for seat, color in enumerate(game.state.colors)
    }
    action_counts = Counter()

    def checked(player, current_game, actions):
        action = player.decide(current_game, actions)
        if not is_valid_action(actions, current_game.state, action):
            raise AssertionError((seed, labels[player.color], action))
        action_counts[(labels[player.color], action.action_type.name)] += 1
        return action

    winner = game.play(decide_fn=checked)
    army_owner, _ = get_largest_army(game.state)
    rows = {}
    for color, name in labels.items():
        board = game.state.board
        rows[name] = dict(
            seat=seat_by_name[name],
            win=winner == color,
            vp=get_actual_victory_points(game.state, color),
            largest_army=army_owner == color,
            longest_road=board.road_color == color,
            road_length=board.road_lengths.get(color, 0),
            two_to_one_ports=sum(
                resource is not None
                for resource in board.get_player_port_resources(color)
            ),
            actions=dict(Counter({
                action: count for (player_name, action), count in action_counts.items()
                if player_name == name
            })),
        )
    return dict(seed=seed, turn_limit=winner is None,
                turns=game.state.num_turns, winner=labels.get(winner), players=rows)


def build_tasks(seed, repeats):
    tasks = []
    for group_index, group in enumerate(combinations(ROSTER, 4)):
        for repeat in range(repeats):
            game_seed = seed + group_index * repeats + repeat
            for order in permutations(group):
                tasks.append((game_seed, order))
    return tasks


def summarize(records):
    summaries = {}
    for name in ROSTER:
        entries = [record['players'][name] for record in records if name in record['players']]
        wins = sum(entry['win'] for entry in entries)
        actions = Counter()
        for entry in entries:
            actions.update(entry['actions'])
        summaries[name] = dict(
            games=len(entries), wins=wins, win_rate=wins / len(entries),
            win_rate_95_wilson=wilson_interval(wins, len(entries)),
            average_vp=sum(e['vp'] for e in entries) / len(entries),
            average_turns=sum(r['turns'] for r in records if name in r['players']) / len(entries),
            largest_army=sum(e['largest_army'] for e in entries),
            longest_road=sum(e['longest_road'] for e in entries),
            average_road_length=sum(e['road_length'] for e in entries) / len(entries),
            average_two_to_one_ports=sum(e['two_to_one_ports'] for e in entries) / len(entries),
            seat_counts=dict(Counter(str(e['seat']) for e in entries)),
            actions=dict(actions),
        )

    pairwise = {}
    for a, b in combinations(ROSTER, 2):
        games = [r for r in records if a in r['players'] and b in r['players']]
        a_wins = sum(r['winner'] == a for r in games)
        b_wins = sum(r['winner'] == b for r in games)
        pairwise[f'{a} vs {b}'] = dict(
            games=len(games), a_wins=a_wins, b_wins=b_wins,
            a_win_rate=a_wins / len(games), b_win_rate=b_wins / len(games),
            average_vp_difference=sum(r['players'][a]['vp'] - r['players'][b]['vp'] for r in games) / len(games),
        )
    return summaries, pairwise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repeats', type=int, default=2,
                        help='board seeds for each four-player lineup (default: 2)')
    parser.add_argument('--seed', type=int, default=30000)
    parser.add_argument('--workers', type=int, default=min(4, os.cpu_count() or 1))
    parser.add_argument('--output', type=Path, default=Path('results/tournament-matrix.json'))
    args = parser.parse_args()
    if args.repeats < 1 or args.workers < 1:
        parser.error('repeats and workers must be positive')

    tasks = build_tasks(args.seed, args.repeats)
    records = []
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        for index, record in enumerate(pool.map(run_one, tasks), 1):
            records.append(record)
            if index % 100 == 0 or index == len(tasks):
                print(f'{index}/{len(tasks)} games complete', flush=True)
    summaries, pairwise = summarize(records)
    report = dict(
        metadata=dict(seed_start=args.seed, repeats=args.repeats, games=len(records),
                      lineup_count=math.comb(len(ROSTER), 4), seats_per_lineup=24,
                      python_hash_seed=os.environ.get('PYTHONHASHSEED'),
                      roster=list(ROSTER),
                      design='Each four-player lineup runs every seat permutation for each board seed.'),
        summaries=summaries, pairwise=pairwise,
        turn_limit_games=sum(record['turn_limit'] for record in records),
        records=records,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(dict(summaries=summaries, turn_limit_games=report['turn_limit_games']), indent=2))


if __name__ == '__main__':
    main()
