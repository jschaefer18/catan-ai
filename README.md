# Catan AI

AI-powered Settlers of Catan agent developed for my BYU-Idaho CS 499 Senior Project.

The project uses the open-source Catanatron game engine to simulate Catan games. The goal is to progressively develop an AI player capable of making strategic decisions based on the current game state and available legal actions.

## Current Progress

- Catanatron environment installed and running
- Complete games can be simulated
- Multiple RandomPlayer games tested
- Custom CatanAIPlayer implemented
- Custom player can complete a full game
- Began inspecting Catanatron legal actions and player decision architecture

## Current AI

The current CatanAIPlayer is intentionally simple and selects the first available legal action. This establishes the basic player architecture before heuristic decision-making is implemented.

## Next Steps

- Inspect Catanatron game state
- Understand board and player-state representation
- Identify important action types
- Begin implementing basic rule-based/heuristic decisions