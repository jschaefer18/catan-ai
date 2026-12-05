"""Compare all four strategy specialists in the same four-player games."""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
import json
import os
from pathlib import Path
import random

from catanatron import Color, Game
from catanatron.game import is_valid_action
from catanatron.state_functions import (
    get_actual_victory_points, get_largest_army,
)
from catan_ai_player import (
    CityArmyPlayer, FrontierBuilderPlayer, HarborTraderPlayer, RoadBaronPlayer,
)


PLAYERS = {
    'City and Army': CityArmyPlayer,
    'Harbor Trader': HarborTraderPlayer,
    'Road Baron': RoadBaronPlayer,
    'Frontier Builder': FrontierBuilderPlayer,
}


def run_one(seed):
    colors = (Color.RED, Color.BLUE, Color.WHITE, Color.ORANGE)
    classes = list(PLAYERS.values())
    desired_seats = classes[seed % len(classes):] + classes[:seed % len(classes)]
    shuffled_indices = random.Random(seed).sample(range(len(colors)), len(colors))
    classes_by_input = [None] * len(colors)
    for seat, input_index in enumerate(shuffled_indices):
        classes_by_input[input_index] = desired_seats[seat]
    players = [cls(color) for cls, color in zip(classes_by_input, colors)]
    player_name = {player.color: type(player).LABEL for player in players}
    players_by_color = {player.color: player for player in players}
    game = Game(players, seed=seed)
    seat = {name: game.state.colors.index(color)
            for color, name in player_name.items()}

    def checked(player, current_game, actions):
        action = player.decide(current_game, actions)
        if not is_valid_action(actions, current_game.state, action):
            raise AssertionError((seed, type(player).__name__, action))
        return action

    winner = game.play(decide_fn=checked)
    army_owner, _ = get_largest_army(game.state)
    board = game.state.board
    ports = {color: board.get_player_port_resources(color) for color in colors}
    return dict(seed=seed, turn_limit=winner is None,
                winner=player_name.get(winner),
                players={player_name[color]: dict(
                    seat=seat[player_name[color]], win=winner == color,
                    vp=get_actual_victory_points(game.state, color),
                    largest_army=army_owner == color,
                    longest_road=board.road_color == color,
                    road_length=board.road_lengths.get(color, 0),
                    target_port=bool(
                        getattr(players_by_color[color], '_harbor_resource', None)
                        and getattr(players_by_color[color], '_harbor_resource', None)
                        in ports[color]),
                    two_to_one_ports=sum(r is not None for r in ports[color]))
                    for color in colors})


def summarize(records):
    result = {}
    for name in PLAYERS:
        games = [r['players'][name] for r in records]
        result[name] = dict(
            games=len(games), wins=sum(g['win'] for g in games),
            win_rate=sum(g['win'] for g in games)/len(games),
            average_vp=sum(g['vp'] for g in games)/len(games),
            largest_army=sum(g['largest_army'] for g in games),
            longest_road=sum(g['longest_road'] for g in games),
            average_road_length=sum(g['road_length'] for g in games)/len(games),
            target_port=sum(g['target_port'] for g in games),
            two_to_one_ports=sum(g['two_to_one_ports'] for g in games),
            seats=dict(Counter(g['seat'] for g in games)))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--games', type=int, default=100)
    parser.add_argument('--seed', type=int, default=27000)
    parser.add_argument('--workers', type=int, default=4)
    parser.add_argument('--output', type=Path,
                        default=Path('results/specialist-round-robin.json'))
    args = parser.parse_args()
    if args.games < 1 or args.workers < 1:
        parser.error('games and workers must be positive')
    records = []
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        for record in pool.map(run_one, range(args.seed, args.seed+args.games)):
            records.append(record)
            if len(records) % 20 == 0:
                print(f'{len(records)}/{args.games} games complete', flush=True)
    report = dict(metadata=dict(seed_start=args.seed, games=args.games,
                    python_hash_seed=os.environ.get('PYTHONHASHSEED'),
                    format='Four specialists play each other in every game'),
                  summaries=summarize(records), records=records)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2)+'\n')
    print(json.dumps(report['summaries'], indent=2))


if __name__ == '__main__':
    main()
