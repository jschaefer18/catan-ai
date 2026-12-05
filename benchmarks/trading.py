"""Compare trading policies against original and explicitly trade-aware opponents."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import json
import os
from pathlib import Path
import time
import statistics
import math

from catanatron import Color, Game
from catanatron.game import is_valid_action
from catanatron.players.value import ValueFunctionPlayer
from catanatron.state_functions import get_actual_victory_points, get_largest_army
from benchmarks.players.before_bottlenecks import CatanAIPlayer
from benchmarks.players.before_trading import CatanAIPlayer as BeforeRoadStrategy
from benchmarks.players.trade_aware_value import TradeAwareValuePlayer
from catanatron.models.enums import ActionType
from benchmarks.evaluate import ActionCounts
from benchmarks.development import summarize

POLICIES = ('baseline', 'bank-only', 'generous', 'adaptive')


def run_one(task):
    policy, seed, action_order, opponent_name = task
    player = BeforeRoadStrategy(Color.RED) if policy == 'baseline' else CatanAIPlayer(Color.RED)
    if policy != 'baseline':
        player.trading_policy = policy
    opponent = ValueFunctionPlayer if opponent_name == 'value' else TradeAwareValuePlayer
    game = Game([player] + [opponent(c) for c in
                (Color.BLUE, Color.WHITE, Color.ORANGE)], seed=seed)
    seat = game.state.colors.index(Color.RED)
    class TradeCounts(ActionCounts):
        def __init__(self):
            super().__init__()
            self.accepts = self.rejects = 0
        def step(self, game, action):
            super().step(game, action)
            if action.action_type in (ActionType.ACCEPT_TRADE, ActionType.REJECT_TRADE):
                if action.color != Color.RED and game.state.colors[game.state.current_trade[-1]] == Color.RED:
                    self.accepts += action.action_type == ActionType.ACCEPT_TRADE
                    self.rejects += action.action_type == ActionType.REJECT_TRADE
    tracker = TradeCounts()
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
    return dict(policy=policy, opponent=opponent_name, accepts=tracker.accepts, rejects=tracker.rejects, seed=seed, seat=seat, win=winner == Color.RED,
                vp=get_actual_victory_points(game.state, Color.RED),
                turn_limit=winner is None, army=get_largest_army(game.state)[0] == Color.RED,
                longest_road=game.state.board.road_color == Color.RED,
                road_length=game.state.board.road_lengths[Color.RED],
                actions=dict(tracker.counts), seconds=time.monotonic()-started)



def run_seed(task):
    seed, policies, action_order, opponent = task
    # Keep matching policies in the same process: native None-containing action
    # hashes can differ between processes even with PYTHONHASHSEED fixed.
    return [run_one((policy, seed, action_order, opponent)) for policy in policies]


def paired_comparisons(records, policies):
    baseline = {r['seed']: r['win'] for r in records if r['policy'] == 'baseline'}
    if not baseline:
        return {}
    output = {}
    for policy in policies:
        if policy == 'baseline':
            continue
        differences = [int(r['win']) - int(baseline[r['seed']])
                       for r in records if r['policy'] == policy]
        mean = statistics.mean(differences)
        radius = 1.96 * statistics.stdev(differences) / math.sqrt(len(differences)) if len(differences) > 1 else None
        output[policy] = dict(difference=mean,
            interval_95=[mean-radius, mean+radius] if radius is not None else None,
            candidate_only=differences.count(1), baseline_only=differences.count(-1))
    return output


def summarize_roads(records):
    summary = summarize(records)
    summary['accepted_responses'] = sum(r['accepts'] for r in records)
    summary['rejected_responses'] = sum(r['rejects'] for r in records)
    summary['completed_player_trades'] = summary['actions'].get('CONFIRM_TRADE', 0)
    summary['longest_road'] = sum(r['longest_road'] for r in records)
    summary['average_road_length'] = sum(r['road_length'] for r in records) / len(records)
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--games', type=int, default=100)
    parser.add_argument('--seed', type=int, default=17000)
    parser.add_argument('--action-order', choices=['native', 'canonical'], default='native')
    parser.add_argument('--workers', type=int, default=4)
    parser.add_argument('--policies', nargs='+', choices=POLICIES, default=list(POLICIES))
    parser.add_argument('--output', type=Path, default=Path('results/trading.json'))
    parser.add_argument('--opponent', choices=['value', 'trade-aware'], default='value')
    args = parser.parse_args()
    if args.games < 1 or args.workers < 1:
        parser.error('games and workers must be positive')
    records = []
    tasks = [(seed, args.policies, args.action_order, args.opponent) for seed in range(args.seed, args.seed+args.games)]
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        for group in pool.map(run_seed, tasks):
            records.extend(group)
            if len(records) % 100 == 0:
                print(f'{len(records)}/{args.games * len(args.policies)} games complete', flush=True)
    report = dict(metadata=dict(seed_start=args.seed, games=args.games,
                    python_hash_seed=os.environ.get('PYTHONHASHSEED'),
                    action_order=args.action_order, paired_policy_worker=True,
                    opponent=args.opponent, seating='engine shuffles identically per seed'),
                  summaries={p: summarize_roads([r for r in records if r['policy'] == p]) for p in args.policies},
                  comparisons=paired_comparisons(records, args.policies), records=records)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2)+'\n')
    print(json.dumps(report['summaries'], indent=2))


if __name__ == '__main__':
    main()
