# Existing move history and replay support

Inspected the local Catanatron source; no replay feature was implemented or
web service started for this investigation.

## Whole-game action history

`game.state.action_records` contains executed actions and their outcomes for
**all players**, in order. `ActionRecord` has `action` and `result` fields.
This includes random outcomes such as dice rolls, stolen resources, and drawn
development cards. A finished in-memory game already has this history; it is
not automatically retained after the process exits by `run_game.py`.

`Game.play_tick()` advances one player decision and returns its `ActionRecord`.
It is a decision step, not necessarily an entire turn.

`GameAccumulator.step(game_before_action, action)` observes every player's
chosen action before execution when attached through `game.play(accumulators=...)`.
It is suitable for separate logging or analysis without modifying CatanAI.
Players also inherit this optional `step` hook through `GameObserver` if they
need to observe other players' actions. Direct `game.execute()` calls do not
dispatch this hook; it is dispatched by `play_tick()`.

## Existing visual replay

The local UI already contains `ReplayScreen` and `ReplayBox`, with a board,
previous/next move buttons, a slider, and a move-number input. `LeftDrawer`
displays the action history for all players. The replay route is
`/replays/:gameId`.

`StepDatabaseAccumulator` saves the starting state and subsequent game history;
its `after()` sets a replay link. The persistence layer records actions plus
outcomes and reconstructs earlier states without asking the AIs to decide again.
Attaching this accumulator before playing preserves the full starting boundary;
saving only a finished state is not a substitute for a full replay from setup.

Using this requires the web frontend/backend and database configuration, plus
registering the custom player with `REGISTRY` in the processes that save/load
it. `REGISTRY.spec_of()` rejects an unregistered `CatanAIPlayer`. The current
`run_game.py` does not register it or attach a database accumulator.

These facilities show **what happened**, including other players' moves and
CatanAI's reactions. They do not automatically capture CatanAI's goal, rejected
alternatives, heuristic scores, or reasons for selecting an action. Explicit
decision explanations would be a separate future enhancement.

## Source locations (relative to sibling `catanatron/`)

- `catanatron/catanatron/game.py`: `Game`, `GameAccumulator`, `play_tick`.
- `catanatron/catanatron/state.py`: `action_records`.
- `catanatron/catanatron/observer.py`: lifecycle hooks.
- `catanatron/catanatron/web/database_accumulator.py`: `StepDatabaseAccumulator`.
- `catanatron/catanatron/web/models.py`: persistence and historical reconstruction.
- `catanatron/catanatron/registry.py`: custom-player registration.
- `ui/src/pages/ReplayScreen.tsx`: whole-game replay page.
- `ui/src/components/ReplayBox.tsx`: navigation controls.
- `ui/src/components/LeftDrawer.tsx`: all-player action log.
