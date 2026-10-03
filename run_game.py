from catanatron import Game, RandomPlayer, Color
from catan_ai_player import CatanAIPlayer

players = [
    CatanAIPlayer(Color.RED),
    RandomPlayer(Color.BLUE),
    RandomPlayer(Color.WHITE),
    RandomPlayer(Color.ORANGE),
]

game = Game(players)
winner = game.play()

print("Game finished")
print("Winner:", winner)