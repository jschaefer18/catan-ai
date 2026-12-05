"""Paired, seat-balanced tournament checks for candidate model improvements."""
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
from catanatron.models.enums import SETTLEMENT
from catanatron.players.value import ValueFunctionPlayer
from catanatron.state_functions import (
    get_actual_victory_points, get_largest_army,
)
from catan_ai_player import (
    CatanAIPlayer, CityArmyPlayer, FrontierBuilderPlayer,
    HarborTraderPlayer, RoadBaronPlayer,
)


BASE_MODELS = {
    'Balanced Catan AI': CatanAIPlayer,
    'City and Army': CityArmyPlayer,
    'Harbor Trader': HarborTraderPlayer,
    'Road Baron': RoadBaronPlayer,
    'Frontier Builder': FrontierBuilderPlayer,
    'ValueFunctionPlayer': ValueFunctionPlayer,
    'RandomPlayer': RandomPlayer,
}
COLORS = (Color.RED, Color.BLUE, Color.WHITE, Color.ORANGE)


class BalancedCandidate(CatanAIPlayer):
    """Test a slightly earlier Monopoly play threshold."""
    monopoly_minimum = 3


class CityArmyCandidate(CityArmyPlayer):
    """Test pursuing Largest Army when a Knight advances toward its threshold."""
    knight_progress_score = 40


class HarborTraderCandidate(HarborTraderPlayer):
    """Require a stronger matching production site before committing to a port."""
    harbor_minimum_site_score = 7


class RoadBaronCandidate(RoadBaronPlayer):
    """Test entering nearby road races only with moderate wood/brick income."""
    road_race_gap = 3
    road_race_min_income = 3


class FrontierBuilderCandidate(FrontierBuilderPlayer):
    """Favor settlements until three are owned, then compare productive cities."""
    city_goal_multiplier = 1.2
    city_min_settlements = 3
    city_min_production_pips = 5

    def build_goal(self, game):
        settlements = len(game.state.buildings_by_color[self.color][SETTLEMENT])
        self.goal_policy = 'expansion' if settlements < 3 else 'city_army'
        return super().build_goal(game)


CANDIDATES = {
    'Balanced Catan AI': BalancedCandidate,
    'City and Army': CityArmyCandidate,
    'Harbor Trader': HarborTraderCandidate,
    'Road Baron': RoadBaronCandidate,
    'Frontier Builder': FrontierBuilderCandidate,
}


def play_game(seed, order, candidate_name, use_candidate):
    """Play a lineup and return result/behavior records for its focal model."""
    random.seed(seed)
    players = []
    names_by_color = {}
    for name, color in zip(order, COLORS):
        cls = (CANDIDATES[name] if use_candidate and name == candidate_name
               else BASE_MODELS[name])
        player = cls(color)
        players.append(player)
        names_by_color[color] = name
    player_by_color = {p.color: p for p in players}
    game = Game(players, seed=seed)
    actions_by_color = Counter()

    def checked(player, current_game, actions):
        action = player.decide(current_game, actions)
        if not is_valid_action(actions, current_game.state, action):
            raise AssertionError((seed, names_by_color[player.color], action))
        actions_by_color[(player.color, action.action_type.name)] += 1
        return action

    winner = game.play(decide_fn=checked)
    target_color = next(color for color, name in names_by_color.items()
                        if name == candidate_name)
    target_player = player_by_color[target_color]
    focus = getattr(target_player, '_harbor_resource', None)
    held_ports = game.state.board.get_player_port_resources(target_color)
    army_owner, _ = get_largest_army(game.state)
    target_actions = Counter({
        action: count for (color, action), count in actions_by_color.items()
        if color == target_color
    })
    return dict(
        seed=seed,
        seat=game.state.colors.index(target_color),
        win=winner == target_color,
        vp=get_actual_victory_points(game.state, target_color),
        turns=game.state.num_turns,
        turn_limit=winner is None,
        largest_army=army_owner == target_color,
        longest_road=game.state.board.road_color == target_color,
        road_length=game.state.board.road_lengths.get(target_color, 0),
        target_port=bool(focus is not None and focus in held_ports),
        specific_two_to_one_ports=sum(resource is not None for resource in held_ports),
        actions=dict(target_actions),
    )


def run_pair(task):
    candidate_name, seed, order, lineup_id = task
    before = play_game(seed, order, candidate_name, False)
    after = play_game(seed, order, candidate_name, True)
    return dict(model=candidate_name, lineup_id=lineup_id,
                lineup=list(order), seed=seed, before=before, after=after)


def build_tasks(seed):
    tasks = []
    # Test each model in all 20 opponent triplets and all 24 input orders.
    # Catanatron shuffles seating, so recording the final actual seat also
    # verifies that each focal policy is evenly exposed to seats 0 through 3.
    for candidate_name in CANDIDATES:
        opponents = [name for name in BASE_MODELS if name != candidate_name]
        for lineup_index, trio in enumerate(combinations(opponents, 3)):
            lineup_id = f'{candidate_name}:{lineup_index}'
            game_seed = seed + list(combinations(opponents, 3)).index(trio)
            for order in permutations((candidate_name, *trio)):
                tasks.append((candidate_name, game_seed, order, lineup_id))
    return tasks


def paired_stats(records):
    n = len(records)
    before_wins = sum(r['before']['win'] for r in records)
    after_wins = sum(r['after']['win'] for r in records)
    after_only = sum(r['after']['win'] and not r['before']['win'] for r in records)
    before_only = sum(r['before']['win'] and not r['after']['win'] for r in records)
    differences = [int(r['after']['win']) - int(r['before']['win']) for r in records]
    mean_difference = statistics.mean(differences)
    vp_differences = [r['after']['vp'] - r['before']['vp'] for r in records]
    blocks = {}
    for record, win_diff, vp_diff in zip(records, differences, vp_differences):
        block = blocks.setdefault(record['lineup_id'], {'win': [], 'vp': []})
        block['win'].append(win_diff)
        block['vp'].append(vp_diff)
    # The same board seed is reused for the 24 seat permutations in a lineup.
    # Treat each lineup/board as an independent block, not each permutation.
    block_win_diffs = [statistics.mean(block['win']) for block in blocks.values()]
    block_vp_diffs = [statistics.mean(block['vp']) for block in blocks.values()]
    se = statistics.stdev(block_win_diffs) / math.sqrt(len(block_win_diffs)) if len(block_win_diffs) > 1 else 0.0
    vp_se = statistics.stdev(block_vp_diffs) / math.sqrt(len(block_vp_diffs)) if len(block_vp_diffs) > 1 else 0.0
    before_actions, after_actions = Counter(), Counter()
    for record in records:
        before_actions.update(record['before']['actions'])
        after_actions.update(record['after']['actions'])

    def mean(field, side):
        return sum(record[side][field] for record in records) / n

    seats = Counter(str(r['before']['seat']) for r in records)
    return dict(
        games=n, before_wins=before_wins, after_wins=after_wins,
        independent_lineup_blocks=len(blocks),
        before_win_rate=before_wins / n, after_win_rate=after_wins / n,
        after_only_wins=after_only, before_only_wins=before_only,
        paired_win_rate_change=mean_difference,
        paired_win_rate_change_95=[mean_difference - 1.96 * se,
                                   mean_difference + 1.96 * se],
        average_vp_before=mean('vp', 'before'), average_vp_after=mean('vp', 'after'),
        average_vp_change=statistics.mean(vp_differences),
        average_vp_change_95=[statistics.mean(vp_differences) - 1.96 * vp_se,
                              statistics.mean(vp_differences) + 1.96 * vp_se],
        largest_army_before=sum(r['before']['largest_army'] for r in records),
        largest_army_after=sum(r['after']['largest_army'] for r in records),
        longest_road_before=sum(r['before']['longest_road'] for r in records),
        longest_road_after=sum(r['after']['longest_road'] for r in records),
        average_road_length_before=mean('road_length', 'before'),
        average_road_length_after=mean('road_length', 'after'),
        focused_port_before=sum(r['before']['target_port'] for r in records),
        focused_port_after=sum(r['after']['target_port'] for r in records),
        mean_specific_two_to_one_ports_before=mean('specific_two_to_one_ports', 'before'),
        mean_specific_two_to_one_ports_after=mean('specific_two_to_one_ports', 'after'),
        before_actions=dict(before_actions), after_actions=dict(after_actions),
        actual_seats=dict(seats),
        turn_limits_before=sum(r['before']['turn_limit'] for r in records),
        turn_limits_after=sum(r['after']['turn_limit'] for r in records),
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--seed', type=int, default=32000)
    parser.add_argument('--workers', type=int, default=min(4, os.cpu_count() or 1))
    parser.add_argument('--output', type=Path,
                        default=Path('results/model-improvements.json'))
    args = parser.parse_args()
    if args.workers < 1:
        parser.error('--workers must be positive')
    tasks = build_tasks(args.seed)
    records = []
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        for index, record in enumerate(pool.map(run_pair, tasks), 1):
            records.append(record)
            if index % 100 == 0 or index == len(tasks):
                print(f'{index}/{len(tasks)} paired comparisons complete', flush=True)
    summaries = {
        name: paired_stats([r for r in records if r['model'] == name])
        for name in CANDIDATES
    }
    report = dict(metadata=dict(
        seed_start=args.seed, paired_comparisons_per_model=480,
        models=list(BASE_MODELS), candidates={
            'Balanced Catan AI': 'Monopoly play threshold 4 -> 3',
            'City and Army': 'Knight progress score 15 -> 40',
            'Harbor Trader': 'minimum matching port-site score 5 -> 7',
            'Road Baron': 'race gap 99 -> 3; minimum wood/brick income 0 -> 3',
            'Frontier Builder': 'expansion goal before 3 settlements; city_army goal from 3 onward',
        },
        design='Each policy pair uses the same seed, input lineup and seat order; all opponent triplets are represented; global random is reset before each game.',
        python_hash_seed=os.environ.get('PYTHONHASHSEED'),
    ), summaries=summaries, records=records)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(summaries, indent=2))


if __name__ == '__main__':
    main()
