"""Run Catanatron's web API with the senior project AI registered."""

import os
from pathlib import Path

from flask import jsonify

from catanatron.registry import REGISTRY, describe
from catanatron.web import create_app
from catanatron.web.models import get_game_state
from catanatron.state_functions import get_actual_victory_points, get_dev_cards_in_hand

from adaptive_player import AdaptiveCatanAIPlayer
from catan_ai_player import (
    CatanAIPlayer, CityArmyPlayer, FrontierBuilderPlayer, HarborTraderPlayer,
    RoadBaronPlayer,
)


class WebPlayerStateMixin:
    """Rebuild per-game helpers when the API restores a player from state."""

    def decide(self, game, playable_actions):
        if not hasattr(self, "_opening"):
            self.before(game)
        return super().decide(game, playable_actions)


class SeniorProjectAI(WebPlayerStateMixin, CatanAIPlayer):
    """The explainable BYU-Idaho senior project Catan player."""

    LABEL = "Catan AI"
    max_trade_offers = 1
    max_trade_shortage = 2


class WebAdaptiveCatanAIPlayer(WebPlayerStateMixin, AdaptiveCatanAIPlayer):
    LABEL = AdaptiveCatanAIPlayer.LABEL


class WebRoadBaronPlayer(WebPlayerStateMixin, RoadBaronPlayer):
    LABEL = RoadBaronPlayer.LABEL


class WebFrontierBuilderPlayer(WebPlayerStateMixin, FrontierBuilderPlayer):
    LABEL = FrontierBuilderPlayer.LABEL


class WebCityArmyPlayer(WebPlayerStateMixin, CityArmyPlayer):
    LABEL = CityArmyPlayer.LABEL


class WebHarborTraderPlayer(WebPlayerStateMixin, HarborTraderPlayer):
    LABEL = HarborTraderPlayer.LABEL


# Keep local games available across Flask's development auto-reloads.
games_dir = Path(__file__).resolve().parent / "results"
games_dir.mkdir(exist_ok=True)
os.environ.setdefault("DATABASE_URL", f"sqlite:///{games_dir / 'web_games.sqlite'}")

app = create_app()
REGISTRY.register("CATAN_AI", SeniorProjectAI, replace=True)
REGISTRY.register("ADAPTIVE_AI", WebAdaptiveCatanAIPlayer, replace=True)
REGISTRY.register("ROAD_BARON", WebRoadBaronPlayer, replace=True)
REGISTRY.register("FRONTIER_BUILDER", WebFrontierBuilderPlayer, replace=True)
REGISTRY.register("CITY_ARMY", WebCityArmyPlayer, replace=True)
REGISTRY.register("HARBOR_TRADER", WebHarborTraderPlayer, replace=True)


@app.errorhandler(ValueError)
def invalid_action(error):
    """Return invalid browser actions as client errors without mutating a game."""
    return jsonify(description=str(error)), 400


@app.get("/api/games/<string:game_id>/players")
def get_game_players(game_id):
    """Return each seat's color and registered model label for the scoreboard."""
    game = get_game_state(game_id)
    finished = game.winning_color() is not None
    return jsonify([
        {
            "color": player.color.value,
            "key": player.registry_key,
            "name": describe(player.registry_key, REGISTRY[player.registry_key])["name"],
            "is_bot": player.is_bot,
            "final_victory_points": get_actual_victory_points(game.state, player.color) if finished else None,
            "final_victory_point_cards": get_dev_cards_in_hand(game.state, player.color, "VICTORY_POINT") if finished else None,
        }
        for player in game.state.players
    ])


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5001, debug=True)
