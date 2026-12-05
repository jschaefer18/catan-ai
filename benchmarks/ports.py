"""Compare port-aware settlement and expansion scoring with the prior player."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import json
from pathlib import Path

from catanatron import Color, Game
from catanatron.models.enums import ActionType, WOOD
from catanatron.game import is_valid_action
from catanatron.players.value import ValueFunctionPlayer
from catanatron.state_functions import get_actual_victory_points, get_largest_army
from benchmarks.players.before_endgame import CatanAIPlayer
from benchmarks.players.before_ports import CatanAIPlayer as BeforePlanning
from ports import port_bonus
from benchmarks.evaluate import ActionCounts
from benchmarks.development import summarize
from benchmarks.trading import paired_comparisons


class Tracker(ActionCounts):
    def __init__(self):
        super().__init__()
        self.first_wood_turn = None
        self.useful_port_settlements = 0
        self.two_to_one_trades = 0
    def step(self, game, action):
        super().step(game, action)
        if action.color == Color.RED:
            if (action.action_type == ActionType.BUILD_SETTLEMENT and not game.state.is_initial_build_phase
                    and port_bonus(game.state.board, Color.RED, action.value) > 0):
                self.useful_port_settlements += 1
            if action.action_type == ActionType.MARITIME_TRADE:
                self.two_to_one_trades += sum(r is not None for r in action.value[:4]) == 2
        if (action.color == Color.RED and action.action_type == ActionType.BUILD_SETTLEMENT
                and self.first_wood_turn is None
                and game.state.board.map.node_production[action.value].get(WOOD, 0) > 0):
            self.first_wood_turn = game.state.num_turns + 1


def run_seed(seed):
    records = []
    for policy, cls in [('baseline', BeforePlanning), ('port-aware', CatanAIPlayer)]:
        tracker = Tracker()
        player = cls(Color.RED)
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
            first_wood_turn=tracker.first_wood_turn, useful_port_settlements=tracker.useful_port_settlements,
            two_to_one_trades=tracker.two_to_one_trades,
            owned_ports=len(game.state.board.get_player_port_resources(Color.RED)), actions=dict(tracker.counts)))
    return records


def summarize_ports(records):
    result = summarize(records)
    for key in ('useful_port_settlements', 'two_to_one_trades', 'owned_ports'):
        result[key] = sum(r[key] for r in records)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--games', type=int, default=200)
    parser.add_argument('--seed', type=int, default=25000)
    parser.add_argument('--workers', type=int, default=4)
    parser.add_argument('--output', type=Path, default=Path('results/ports.json'))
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
        summaries={p: summarize_ports([r for r in records if r['policy'] == p]) for p in ('baseline', 'port-aware')},
        comparisons=paired_comparisons(records, ['port-aware']), records=records)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2)+'\n')
    print(json.dumps({k: v for k, v in report.items() if k != 'records'}, indent=2))


if __name__ == '__main__':
    main()
