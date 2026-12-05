"""Evaluate the current AI against a retained baseline on matching seeds."""
import argparse
import json
import os
from collections import Counter
from pathlib import Path

from catanatron import Color, Game, RandomPlayer
from catanatron.game import GameAccumulator
from catanatron.players.value import ValueFunctionPlayer
from catanatron.state_functions import get_actual_victory_points
from catan_ai_player import CatanAIPlayer
from benchmarks.players.baseline import CatanAIPlayer as OriginalPlayer
from benchmarks.players.before_roads import CatanAIPlayer as BeforeRoadsPlayer
from benchmarks.players.before_development import CatanAIPlayer as BeforeDevelopmentPlayer
from benchmarks.players.before_goals import CatanAIPlayer as BeforeGoalsPlayer
from benchmarks.players.before_discard import CatanAIPlayer as BeforeDiscardPlayer
from benchmarks.players.before_longest_road import CatanAIPlayer as BeforeRoadStrategyPlayer
from benchmarks.players.before_no_goal import CatanAIPlayer as BeforeNoGoalPlayer
from benchmarks.players.before_trading import CatanAIPlayer as BeforeTradingPlayer
from benchmarks.players.before_bottlenecks import CatanAIPlayer as BeforeBottlenecksPlayer
from benchmarks.players.before_ports import CatanAIPlayer as BeforePortsPlayer
from benchmarks.players.before_endgame import CatanAIPlayer as BeforeEndgamePlayer
from benchmarks.players.before_trade_discards import CatanAIPlayer as BeforeTradeDiscardsPlayer


class ActionCounts(GameAccumulator):
    def __init__(self):
        self.counts = Counter()

    def step(self, game, action):
        if action.color == Color.RED:
            self.counts[action.action_type.name] += 1


def evaluate(player_class, opponent, games, seed):
    records, counts = [], Counter()
    for game_seed in range(seed, seed + games):
        tracker = ActionCounts()
        game = Game([player_class(Color.RED)] + [opponent(c) for c in
                    (Color.BLUE, Color.WHITE, Color.ORANGE)], seed=game_seed)
        winner = game.play(accumulators=[tracker])
        counts.update(tracker.counts)
        records.append(dict(seed=game_seed, winner=winner.name if winner else None,
            vp=get_actual_victory_points(game.state, Color.RED), actions=dict(tracker.counts)))
        if len(records) % 20 == 0:
            print(f'{player_class.__module__}: {len(records)}/{games}', flush=True)
    return dict(wins=sum(r['winner'] == 'RED' for r in records), games=games,
                average_vp=sum(r['vp'] for r in records)/games,
                turn_limit_games=sum(r['winner'] is None for r in records),
                actions=dict(counts), records=records)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--games', type=int, default=100)
    parser.add_argument('--seed', type=int, default=0)
    parser.add_argument('--opponent', choices=['value', 'random'], default='value')
    parser.add_argument('--baseline', choices=['original', 'before-roads', 'before-development', 'before-goals', 'before-discard', 'before-longest-road', 'before-no-goal', 'before-trading', 'before-bottlenecks', 'before-ports', 'before-endgame', 'before-trade-discards'], default='before-trade-discards')
    parser.add_argument('--output', type=Path, default=Path('results/evaluation.json'))
    args = parser.parse_args()
    if args.games < 1:
        parser.error('--games must be positive')
    opponent = ValueFunctionPlayer if args.opponent == 'value' else RandomPlayer
    baseline = {'original': OriginalPlayer, 'before-roads': BeforeRoadsPlayer,
                'before-development': BeforeDevelopmentPlayer,
                'before-goals': BeforeGoalsPlayer, 'before-discard': BeforeDiscardPlayer,
                'before-longest-road': BeforeRoadStrategyPlayer,
                'before-no-goal': BeforeNoGoalPlayer, 'before-trading': BeforeTradingPlayer,
                'before-bottlenecks': BeforeBottlenecksPlayer, 'before-ports': BeforePortsPlayer, 'before-endgame': BeforeEndgamePlayer,
                'before-trade-discards': BeforeTradeDiscardsPlayer}[args.baseline]
    report = {name: evaluate(cls, opponent, args.games, args.seed)
              for name, cls in [('baseline', baseline), ('current', CatanAIPlayer)]}
    report['metadata'] = dict(opponent=args.opponent, baseline=args.baseline,
        seed_start=args.seed, python_hash_seed=os.environ.get('PYTHONHASHSEED'))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps({name: {k: v for k, v in report[name].items() if k != 'records'}
                      for name in ('baseline', 'current')}, indent=2))


if __name__ == '__main__':
    main()
