from catanatron import Game, RandomPlayer, Color
from catanatron.players.value import ValueFunctionPlayer
from catan_ai_player import CatanAIPlayer

players = [
    CatanAIPlayer(Color.RED),
    ValueFunctionPlayer(Color.BLUE),
    ValueFunctionPlayer(Color.WHITE),
    ValueFunctionPlayer(Color.ORANGE),
]

playersTwo = [
    CatanAIPlayer(Color.RED),
    RandomPlayer(Color.BLUE),
    RandomPlayer(Color.WHITE),
    RandomPlayer(Color.ORANGE),
]

game = Game(players)
winner = game.play()

print("Game finished")
print("Winner:", winner)