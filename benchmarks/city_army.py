"""Screen City and Army specialist settings against the balanced AI."""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
import json
import os
from pathlib import Path

from catanatron import Color, Game
from catanatron.game import is_valid_action
from catanatron.players.value import ValueFunctionPlayer
from catanatron.state_functions import (
    get_actual_victory_points, get_largest_army,
)
from catan_ai_player import CatanAIPlayer, CityArmyPlayer
from benchmarks.evaluate import ActionCounts


CONFIGS = {
    'balanced': None,
    'city-neutral': (1.2, {'ORE': 1.15, 'WHEAT': 1.2, 'SHEEP': 0.95}),
    'city-adaptive': (1.4, {'ORE': 1.3, 'WHEAT': 1.25, 'SHEEP': 1.05}),
    'city-invest': (1.6, {'ORE': 1.5, 'WHEAT': 1.35, 'SHEEP': 1.1}),
}


def run_one(task):
    policy, seed = task
    if policy == 'balanced':
        player = CatanAIPlayer(Color.RED)
    else:
        player = CityArmyPlayer(Color.RED)
        from catanatron.models.enums import ORE, WHEAT, SHEEP
        city_bias, multipliers = CONFIGS[policy]
        player.city_goal_multiplier = city_bias
        player.opening_resource_multipliers = {
            {'ORE': ORE, 'WHEAT': WHEAT, 'SHEEP': SHEEP}[name]: value
            for name, value in multipliers.items()
        }
    game = Game([player] + [ValueFunctionPlayer(c) for c in
                (Color.BLUE, Color.WHITE, Color.ORANGE)], seed=seed)
    seat = game.state.colors.index(Color.RED)
    tracker = ActionCounts()

    def checked(actor, current_game, actions):
        action = actor.decide(current_game, actions)
        if not is_valid_action(actions, current_game.state, action):
            raise AssertionError((seed, policy, action))
        return action

    winner = game.play(accumulators=[tracker], decide_fn=checked)
    return dict(policy=policy, seed=seed, seat=seat, win=winner == Color.RED,
                vp=get_actual_victory_points(game.state, Color.RED),
                army=get_largest_army(game.state)[0] == Color.RED,
                turn_limit=winner is None, actions=dict(tracker.counts))


def summarize(records):
    n = len(records)
    wins = sum(r['win'] for r in records)
    actions = Counter()
    for record in records:
        actions.update(record['actions'])
    army_count = sum(r['army'] for r in records)
    z = 1.96
    rate = wins / n
    center = (rate + z*z/(2*n)) / (1 + z*z/n)
    radius = z*((rate*(1-rate)/n + z*z/(4*n*n))**0.5)/(1 + z*z/n)
    return dict(games=n, wins=wins, win_rate=rate,
                win_rate_95=[center-radius, center+radius],
                average_vp=sum(r['vp'] for r in records)/n,
                largest_army=army_count, largest_army_rate=army_count/n,
                turn_limit=sum(r['turn_limit'] for r in records),
                seats=dict(Counter(r['seat'] for r in records)), actions=dict(actions))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--games', type=int, default=100)
    parser.add_argument('--seed', type=int, default=20000)
    parser.add_argument('--workers', type=int, default=4)
    parser.add_argument('--policies', nargs='+', choices=CONFIGS, default=list(CONFIGS))
    parser.add_argument('--output', type=Path, default=Path('results/city-army-screen.json'))
    args = parser.parse_args()
    if args.games < 1 or args.workers < 1:
        parser.error('games and workers must be positive')
    tasks = [(policy, seed) for seed in range(args.seed, args.seed + args.games)
             for policy in args.policies]
    records = []
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        for record in pool.map(run_one, tasks):
            records.append(record)
            if len(records) % 50 == 0:
                print(f'{len(records)}/{len(tasks)} games complete', flush=True)
    report = dict(metadata=dict(seed_start=args.seed, games=args.games,
                    python_hash_seed=os.environ.get('PYTHONHASHSEED'),
                    opponent='three ValueFunctionPlayers',
                    seating='engine shuffles identically per seed'),
                  summaries={policy: summarize([r for r in records if r['policy'] == policy])
                             for policy in args.policies}, records=records)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(report['summaries'], indent=2))


if __name__ == '__main__':
    main()
