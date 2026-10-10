from catanatron import Player


class CatanAIPlayer(Player):
    def decide(self, game, playable_actions):
        for action in playable_actions:
            if action.action_type.name == "BUILD_SETTLEMENT":
                return action

        for action in playable_actions:
            if action.action_type.name == "BUILD_CITY":
                return action

        for action in playable_actions:
            if action.action_type.name == "BUILD_ROAD":
                return action

        for action in playable_actions:
            if action.action_type.name == "BUY_DEVELOPMENT_CARD":
                return action

        return playable_actions[0]