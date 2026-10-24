"""Seeded dynamic-building-goal comparison with per-game results."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import json
import os
from pathlib import Path
import time

from catanatron import Color, Game
from catanatron.game import is_valid_action
from catanatron.players.value import ValueFunctionPlayer
from catanatron.state_functions import get_actual_victory_points, get_largest_army
from benchmarks.players.before_discard import CatanAIPlayer
from benchmarks.players.before_goals import CatanAIPlayer as BeforeGoals
from benchmarks.evaluate import ActionCounts
from benchmarks.development import summarize

# Third field retains the original road behavior for the first experiment.
POLICIES = {'baseline': None, 'closest': ('closest', False, True),
            'productive': ('productive', False, True), 'income': ('income', False, True),
            'protected': ('productive', True, True),
            'productive-safe': ('productive', False, False),
            'expansion': ('expansion', False, False),
            'conservative': ('conservative', False, False)}


def run_one(task):
    policy, seed, action_order = task
    player = BeforeGoals(Color.RED) if policy == 'baseline' else CatanAIPlayer(Color.RED)
    if policy != 'baseline':
        player.goal_policy, player.protect_close_goal, player.expand_with_open_site = POLICIES[policy]
    game = Game([player] + [ValueFunctionPlayer(c) for c in
                (Color.BLUE, Color.WHITE, Color.ORANGE)], seed=seed)
    seat = game.state.colors.index(Color.RED)
    tracker = ActionCounts()
    def checked(player, game, actions):
        # A hash seed does not stabilize every set ordering (e.g. None hashes).
        # Optionally use canonical ordering as a tie-breaking sensitivity check.
        ordered = sorted(actions, key=lambda a: (a.action_type.name, repr(a.value))) if action_order == 'canonical' else actions
        action = player.decide(game, ordered)
        if not is_valid_action(actions, game.state, action):
            raise AssertionError((seed, policy, action))
        return action
    started = time.monotonic()
    winner = game.play(accumulators=[tracker], decide_fn=checked)
    return dict(policy=policy, seed=seed, seat=seat, win=winner == Color.RED,
                vp=get_actual_victory_points(game.state, Color.RED),
                turn_limit=winner is None, army=get_largest_army(game.state)[0] == Color.RED,
                actions=dict(tracker.counts), seconds=time.monotonic()-started)



def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--games', type=int, default=100)
    parser.add_argument('--seed', type=int, default=3000)
    parser.add_argument('--action-order', choices=['native', 'canonical'], default='native')
    parser.add_argument('--workers', type=int, default=4)
    parser.add_argument('--policies', nargs='+', choices=POLICIES, default=list(POLICIES))
    parser.add_argument('--output', type=Path, default=Path('results/goals.json'))
    args = parser.parse_args()
    if args.games < 1 or args.workers < 1:
        parser.error('games and workers must be positive')
    records = []
    tasks = [(p, seed, args.action_order) for seed in range(args.seed, args.seed+args.games) for p in args.policies]
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        for record in pool.map(run_one, tasks):
            records.append(record)
            if len(records) % 50 == 0:
                print(f'{len(records)}/{len(tasks)} games complete', flush=True)
    report = dict(metadata=dict(seed_start=args.seed, games=args.games,
                    python_hash_seed=os.environ.get('PYTHONHASHSEED'),
                    action_order=args.action_order,
                    opponent='three ValueFunctionPlayers', seating='engine shuffles identically per seed'),
                  summaries={p: summarize([r for r in records if r['policy'] == p]) for p in args.policies},
                  records=records)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2)+'\n')
    print(json.dumps(report['summaries'], indent=2))


if __name__ == '__main__':
    main()
