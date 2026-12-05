"""Bounded same-worker comparison of bottleneck-aware planning."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import json
from pathlib import Path

from catanatron import Color, Game
from catanatron.models.enums import ActionType, WOOD
from catanatron.game import is_valid_action
from catanatron.players.value import ValueFunctionPlayer
from catanatron.state_functions import get_actual_victory_points, get_largest_army
from catan_ai_player import CatanAIPlayer
from benchmarks.players.before_bottlenecks import CatanAIPlayer as BeforePlanning
from benchmarks.evaluate import ActionCounts
from benchmarks.development import summarize
from benchmarks.trading import paired_comparisons


class Tracker(ActionCounts):
    def __init__(self):
        super().__init__()
        self.first_wood_turn = None
    def step(self, game, action):
        super().step(game, action)
        if (action.color == Color.RED and action.action_type == ActionType.BUILD_SETTLEMENT
                and self.first_wood_turn is None
                and game.state.board.map.node_production[action.value].get(WOOD, 0) > 0):
            self.first_wood_turn = game.state.num_turns + 1


def run_seed(seed):
    records = []
    for policy, cls in [('baseline', BeforePlanning), ('combined', CatanAIPlayer)]:
        tracker = Tracker()
        player = cls(Color.RED)
        if policy == 'combined':
            player.strategic_planning = True
            player.port_aware_expansion = False
            player.endgame_finisher = False
            player.trade_aware_discards = False
        game = Game([player] + [ValueFunctionPlayer(c) for c in
                    (Color.BLUE, Color.WHITE, Color.ORANGE)], seed=seed)
        def checked(player, current, actions):
            action = player.decide(current, actions)
            if not is_valid_action(actions, current.state, action):
                raise AssertionError((seed, policy, action))
            return action
        winner = game.play(accumulators=[tracker], decide_fn=checked)
        records.append(dict(policy=policy, seed=seed, win=winner == Color.RED,
            vp=get_actual_victory_points(game.state, Color.RED),
            army=get_largest_army(game.state)[0] == Color.RED,
            seat=game.state.colors.index(Color.RED), turn_limit=winner is None,
            first_wood_turn=tracker.first_wood_turn, actions=dict(tracker.counts)))
    return records


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--games', type=int, default=200)
    parser.add_argument('--seed', type=int, default=23000)
    parser.add_argument('--workers', type=int, default=4)
    parser.add_argument('--output', type=Path, default=Path('results/bottlenecks.json'))
    args = parser.parse_args()
    if args.games < 1 or args.workers < 1:
        parser.error('games and workers must be positive')
    records = []
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        for group in pool.map(run_seed, range(args.seed, args.seed+args.games)):
            records.extend(group)
            if len(records) % 100 == 0:
                print(f'{len(records)}/{2*args.games} games complete', flush=True)
    report = dict(metadata=dict(seed=args.seed, games=args.games,
        opponent='three ValueFunctionPlayers', same_worker_per_seed=True, action_order='native'),
        summaries={p: summarize([r for r in records if r['policy'] == p]) for p in ('baseline', 'combined')},
        comparisons=paired_comparisons(records, ['combined']), records=records)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2)+'\n')
    print(json.dumps({k: v for k, v in report.items() if k != 'records'}, indent=2))


if __name__ == '__main__':
    main()
