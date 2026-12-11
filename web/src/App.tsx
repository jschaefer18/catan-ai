import { useEffect, useRef, useState } from "react";
import { ArrowLeft, ArrowRight, ArrowRightLeft, Check, ChevronDown, Compass, Eye, Leaf, LoaderCircle, Pause, Play, Ship, Sparkles, Swords, Users } from "lucide-react";

type PlayerOption = { key: string; name: string; description?: string; is_bot: boolean };
type GamePlayer = { color: string; key: string; name: string; is_bot: boolean; final_victory_points?: number | null; final_victory_point_cards?: number | null };
type Seat = { kind: "human" | "ai"; aiKey: string };
type GameAction = [string, string, unknown];
type BoardTile = { coordinate: [number, number, number]; tile: { type: string; id?: number; number?: number | null; resource?: string | null; direction?: string } };
type GameNode = { id: number; tile_coordinate: [number, number, number]; direction: string; building: string | null; color: string | null };
type GameEdge = { id: [number, number]; tile_coordinate: [number, number, number]; direction: string; color: string | null };
type GameView = { tiles: BoardTile[]; nodes: Record<string, GameNode>; edges: GameEdge[]; current_color: string; current_prompt: string; current_playable_actions: GameAction[]; bot_colors: string[]; colors: string[]; player_state: Record<string, number | boolean | string>; longest_roads_by_player?: Record<string, number>; robber_coordinate: [number, number, number]; current_trade: number[]; winning_color: string | null; num_turns: number };
const tones = ["#bd6547", "#4d8190", "#e87524", "#71865c"];
const colorTones: Record<string, string> = { RED: "#bd6547", BLUE: "#4d8190", ORANGE: "#e87524", WHITE: "#89908a" };
const resourceColors: Record<string, string> = { WOOD: "#748b60", BRICK: "#bb8162", SHEEP: "#b7cf8d", WHEAT: "#d2bc79", ORE: "#82939a" };
const adaptiveProfileNames: Record<string, string> = { balanced: "Balanced", city_army: "City & Army", harbor_trader: "Harbor Trader", road_baron: "Road Baron", frontier_builder: "Frontier Builder" };

const demoPlayers: PlayerOption[] = [
  { key: "HUMAN", name: "You", is_bot: false },
  { key: "CATAN_AI", name: "Catan AI", description: "Balanced strategic play", is_bot: true },
  { key: "ADAPTIVE_AI", name: "Adaptive Catan AI", description: "Chooses a strategy profile to fit the current opportunity", is_bot: true },
  { key: "ROAD_BARON", name: "Road Baron", description: "Chases Longest Road from farther away", is_bot: true },
  { key: "FRONTIER_BUILDER", name: "Frontier Builder", description: "Prioritizes new settlements and production", is_bot: true },
  { key: "CATANATRON", name: "Catanatron", description: "Engine benchmark opponent", is_bot: true },
  { key: "WEIGHTED_RANDOM", name: "Weighted Random", description: "A lighter opponent", is_bot: true },
];

function App() {
  const [players, setPlayers] = useState<PlayerOption[]>(demoPlayers);
  const [seats, setSeats] = useState<Seat[]>([{ kind: "human", aiKey: "CATAN_AI" }, { kind: "ai", aiKey: "CATAN_AI" }, { kind: "ai", aiKey: "CATANATRON" }]);
  const [gameId, setGameId] = useState(() => sessionStorage.getItem("settlers-current-game") ?? "");
  const [screen, setScreen] = useState<"home" | "setup" | "game">(() => sessionStorage.getItem("settlers-current-game") ? "game" : "home");
  const [gameView, setGameView] = useState<GameView | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [buildMode, setBuildMode] = useState<"BUILD_ROAD" | "BUILD_SETTLEMENT" | "BUILD_CITY" | null>(null);
  const [simulationMode, setSimulationMode] = useState(() => sessionStorage.getItem("settlers-simulation-mode") === "true");
  const [simulationRunning, setSimulationRunning] = useState(false);
  const [simulationDelay, setSimulationDelay] = useState(1000);
  const [spectatorSetup, setSpectatorSetup] = useState(false);
  const [humanName, setHumanName] = useState(() => sessionStorage.getItem("settlers-player-name") ?? "You");
  const [gamePlayers, setGamePlayers] = useState<GamePlayer[]>([]);
  const simulationGeneration = useRef(0);
  const simulationDelayRef = useRef(1000);
  const simulationWait = useRef<{ timer: number; finish: () => void } | null>(null);
  const skipGameLoad = useRef<string | null>(null);

  useEffect(() => {
    fetch("/api/players").then((response) => {
      if (!response.ok) throw new Error("Game server is unavailable");
      return response.json();
    }).then((available: PlayerOption[]) => {
      if (available.length) setPlayers(available);
    }).catch(() => { /* Keep the setup preview usable while the local API is starting. */ });
  }, []);

  useEffect(() => {
    if (!gameId) return;
    if (skipGameLoad.current === gameId) {
      skipGameLoad.current = null;
      return;
    }
    let active = true;
    Promise.all([
      fetch(`/api/games/${gameId}/states/latest${simulationMode ? "" : "?as=RED"}`),
      fetch(`/api/games/${gameId}/players`),
    ]).then(async ([stateResponse, playersResponse]) => {
      if (!stateResponse.ok) throw new Error("This saved game is unavailable. Start a new game to continue.");
      if (!playersResponse.ok) throw new Error("The player names could not be loaded.");
      return [await stateResponse.json() as GameView, await playersResponse.json() as GamePlayer[]] as const;
    }).then(([state, roster]) => { if (active) { setGameView(state); setGamePlayers(roster); setError(""); } }).catch((reason) => { if (active) setError(reason instanceof Error ? reason.message : "The game board could not be loaded."); });
    return () => { active = false; };
  }, [gameId, simulationMode]);

  const aiPlayers = players.filter((player) => player.is_bot);
  const setCount = (count: number) => setSeats((previous) => {
    const next: Seat[] = Array.from({ length: count }, (_, index): Seat => previous[index] ?? { kind: "ai", aiKey: aiPlayers[0]?.key ?? "CATAN_AI" });
    if (spectatorSetup) return next.map((seat) => ({ ...seat, kind: "ai" }));
    next[0] = { ...next[0], kind: "human" };
    return next;
  });

  function openHumanSetup() {
    setSpectatorSetup(false);
    setSeats((previous) => previous.map((seat, index) => index === 0 ? { ...seat, kind: "human" } : seat));
    setScreen("setup");
  }

  function openSpectatorSetup() {
    setSpectatorSetup(true);
    const defaults = ["CATAN_AI", "ADAPTIVE_AI", "ROAD_BARON", "CATANATRON"];
    setSeats(defaults.map((key) => ({ kind: "ai", aiKey: aiPlayers.some((player) => player.key === key) ? key : aiPlayers[0]?.key ?? "CATAN_AI" })));
    setScreen("setup");
  }

  async function submitAction(action?: GameAction) {
    if (!gameId || loading) return;
    setLoading(true); setError("");
    try {
      const send = async (next?: GameAction) => {
        const response = await fetch(`/api/games/${gameId}/actions?as=RED`, {
          method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(next ?? {}),
        });
        const text = await response.text();
        if (!response.ok) {
          const detail = response.headers.get("content-type")?.includes("application/json")
            ? (() => { try { return (JSON.parse(text) as { description?: string }).description; } catch { return undefined; } })()
            : undefined;
          throw new Error(detail ? `Game action failed (${response.status}). ${detail}` : `Game action failed (${response.status}). Check the Python API terminal for details.`);
        }
        try { return JSON.parse(text) as GameView; } catch { throw new Error("The game server returned an invalid response."); }
      };
      let view = await send(action);
      let ticks = 0;
      while (!view.winning_color && view.bot_colors.includes(view.current_color) && ticks < 300) {
        view = await send();
        ticks += 1;
      }
      setGameView(view);
      if (view.winning_color) {
        const response = await fetch(`/api/games/${gameId}/players`);
        if (response.ok) setGamePlayers(await response.json() as GamePlayer[]);
      }
      setBuildMode(null);
      if (ticks === 300 && view.bot_colors.includes(view.current_color)) setError("The AI turn took too long. Try again in a moment.");
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not submit that move.");
    } finally { setLoading(false); }
  }

  const actionForNode = (nodeId: number) => gameView?.current_playable_actions.find((action) =>
    ["BUILD_SETTLEMENT", "BUILD_CITY"].includes(action[1]) && action[2] === nodeId && (!buildMode || action[1] === buildMode),
  );
  const actionForEdge = (edge: [number, number]) => gameView?.current_playable_actions.find((action) => {
    if ((buildMode && buildMode !== "BUILD_ROAD") || action[1] !== "BUILD_ROAD" || !Array.isArray(action[2])) return false;
    return [...action[2] as number[]].sort((a,b) => a-b).join(",") === [...edge].sort((a,b) => a-b).join(",");
  });
  const actionForTile = (coordinate: number[]) => gameView?.current_playable_actions.find((action) => action[1] === "MOVE_ROBBER" && Array.isArray(action[2]) && Array.isArray(action[2][0]) && (action[2][0] as number[]).join(",") === coordinate.join(","));
  const maritimeTrades = gameView?.current_playable_actions.filter((action) => action[1] === "MARITIME_TRADE") ?? [];

  async function startGame() {
    await createGame(seats.map((seat) => seat.kind === "human" ? "HUMAN" : seat.aiKey));
  }

  async function startSimulation() {
    await createGame(seats.map((seat) => seat.aiKey), true);
  }

  async function createGame(playerSpecs: string[], watchAIs = false) {
    setError(""); setLoading(true);
    try {
      const response = await fetch("/api/games", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ players: playerSpecs, map_template: "BASE", vps_to_win: 10, discard_limit: 7, friendly_robber: false }) });
      const responseText = await response.text();
      let payload: { game_id?: string; description?: string } = {};
      if (responseText && response.headers.get("content-type")?.includes("application/json")) {
        try { payload = JSON.parse(responseText); } catch { /* Report the HTTP response below. */ }
      }
      if (!response.ok) throw new Error(payload.description || `Game server returned HTTP ${response.status}.`);
      if (!payload.game_id) throw new Error("The game server returned an empty response. Start or restart the Python API and try again.");
      sessionStorage.setItem("settlers-current-game", payload.game_id);
      sessionStorage.setItem("settlers-player-name", humanName.trim() || "Player");
      if (watchAIs) sessionStorage.setItem("settlers-simulation-mode", "true");
      else sessionStorage.removeItem("settlers-simulation-mode");
      if (watchAIs) skipGameLoad.current = payload.game_id;
      setSimulationMode(watchAIs);
      setGameId(payload.game_id);
      setGameView(null);
      setGamePlayers([]);
      setBuildMode(null);
      setSimulationRunning(false);
      setScreen("game");
      if (watchAIs) {
        const [stateResponse, playersResponse] = await Promise.all([
          fetch(`/api/games/${payload.game_id}/states/latest`),
          fetch(`/api/games/${payload.game_id}/players`),
        ]);
        if (!stateResponse.ok) throw new Error("The new AI game could not be loaded.");
        if (!playersResponse.ok) throw new Error("The AI player names could not be loaded.");
        const initialView = await stateResponse.json() as GameView;
        setGamePlayers(await playersResponse.json() as GamePlayer[]);
        setGameView(initialView);
        setLoading(false);
        void runSimulation(payload.game_id, initialView);
      }
    } catch (reason) {
      setError(reason instanceof TypeError
        ? "Could not reach the game server at localhost:5001. Start the Python API in a second terminal and try again."
        : reason instanceof Error ? reason.message : "Could not reach the game server.");
    } finally { setLoading(false); }
  }

  async function runSimulation(id: string, startingView: GameView) {
    const generation = ++simulationGeneration.current;
    setSimulationRunning(true);
    let view = startingView;
    try {
      while (simulationGeneration.current === generation && !view.winning_color) {
        setLoading(true);
        const opening = view.current_prompt.startsWith("BUILD_INITIAL_");
        const turnsBefore = view.num_turns;
        let ticks = 0;
        do {
          if (simulationGeneration.current !== generation) break;
          const response = await fetch(`/api/games/${id}/actions`, {
            method: "POST", headers: { "Content-Type": "application/json" }, body: "{}",
          });
          const text = await response.text();
          if (!response.ok) throw new Error(`AI turn failed (${response.status}). Check the Python API terminal for details.`);
          view = JSON.parse(text) as GameView;
          ticks += 1;
          if (opening || view.winning_color || view.num_turns > turnsBefore) break;
        } while (ticks < 80);
        setLoading(false);
        if (simulationGeneration.current !== generation) break;
        if (!opening && !view.winning_color && view.num_turns === turnsBefore && ticks >= 80) {
          throw new Error("This AI turn took too many actions. Pause the simulation and try a new game.");
        }
        setGameView(view);
        if (view.winning_color) {
          const response = await fetch(`/api/games/${id}/players`);
          if (response.ok) setGamePlayers(await response.json() as GamePlayer[]);
          break;
        }
        await waitForSimulationTurn();
      }
    } catch (reason) {
      if (simulationGeneration.current === generation) {
        setError(reason instanceof Error ? reason.message : "The AI simulation stopped unexpectedly.");
      }
    } finally {
      if (simulationGeneration.current === generation) {
        setSimulationRunning(false);
        setLoading(false);
      }
    }
  }

  function pauseSimulation() {
    simulationGeneration.current += 1;
    if (simulationWait.current) {
      window.clearTimeout(simulationWait.current.timer);
      simulationWait.current.finish();
    }
    setSimulationRunning(false);
  }

  function resumeSimulation() {
    if (gameId && gameView && !gameView.winning_color) void runSimulation(gameId, gameView);
  }

  function chooseSimulationDelay(delay: number) {
    simulationDelayRef.current = delay;
    setSimulationDelay(delay);
    if (simulationWait.current) {
      window.clearTimeout(simulationWait.current.timer);
      simulationWait.current.timer = window.setTimeout(simulationWait.current.finish, delay);
    }
  }

  function waitForSimulationTurn() {
    return new Promise<void>((resolve) => {
      const finish = () => {
        simulationWait.current = null;
        resolve();
      };
      simulationWait.current = { timer: window.setTimeout(finish, simulationDelayRef.current), finish };
    });
  }

  return <main className="site-shell">
    <header className="topbar">
      <a className="brand" href="#top" onClick={() => setScreen("home")}><span className="brand-mark"><Compass size={19} /></span><span>SETTLERS<small>CATAN AI PROJECT</small></span></a>
      <nav><a href="#how-it-works">How to play</a><a href="#about">The project</a></nav>
      <button className="nav-cta" onClick={openHumanSetup}>Start a game <ArrowRight size={16}/></button>
    </header>

    {screen === "game" ? <section className="game-page">
      <button className="back-link" onClick={() => { pauseSimulation(); sessionStorage.removeItem("settlers-current-game"); sessionStorage.removeItem("settlers-simulation-mode"); setScreen("setup"); setGameId(""); setGameView(null); setSimulationMode(false); }}><ArrowLeft size={16}/> Back to setup</button>
      <div className="setup-heading"><div className="eyebrow"><span/> {gameView?.winning_color ? "THE GAME IS COMPLETE" : simulationMode ? "LIVE AI MATCH" : "THE ISLAND IS READY"}</div><h1>{gameView ? gameView.winning_color ? `${gameView.winning_color} wins.` : gameTitle(gameView.current_prompt) : "The island is ready."}</h1><p>{gameView ? gameView.winning_color ? "The final board and result are shown below." : simulationMode ? `Watch ${gamePlayers.length} strategy profiles play the island.` : "Your board and available moves update after every action." : "Your table is set. Place your opening settlement to begin."}</p></div>
      {gameView ? <div className="live-board-wrap"><div className="board-meta"><span>{gameView.winning_color ? `WINNER: ${gameView.winning_color}` : simulationMode ? `AI MATCH · TURN ${gameView.num_turns + 1}` : `YOUR TURN · ${gameView.current_prompt.replaceAll("_", " ")}`}</span><span>GAME {gameId.slice(0, 8).toUpperCase()}</span></div>
      {simulationMode && <div className="simulation-controls"><div><Eye size={16}/><span><b>Watch mode</b><small>{simulationRunning ? `AIs play one turn every ${simulationDelay / 1000} seconds` : gameView.winning_color ? "Match complete" : "Simulation paused"}</small></span></div><label>Turn delay<select value={simulationDelay} onChange={(event) => chooseSimulationDelay(Number(event.target.value))}><option value={500}>0.5 sec</option><option value={750}>0.75 sec</option><option value={1000}>1 sec</option><option value={1250}>1.25 sec</option><option value={1500}>1.5 sec</option><option value={2000}>2 sec</option><option value={5000}>5 sec</option></select></label>{!gameView.winning_color && (simulationRunning ? <button disabled={loading} onClick={pauseSimulation}><Pause size={14}/> Pause</button> : <button onClick={resumeSimulation}><Play size={14}/> Resume</button>)}</div>}
      <div className="play-instructions" aria-live="polite">
        {["DECIDE_TRADE", "DECIDE_ACCEPTEES"].includes(gameView.current_prompt)
          ? "Review the offer, then choose whether to accept, reject, or confirm it below."
          : gameView.winning_color
            ? `${gameView.winning_color} has won the island.`
            : simulationMode
              ? `Now acting: ${gameView.current_color}. The board updates after each player's turn.`
              : instructionFor(gameView.current_prompt, gameView.current_color)}
        {buildMode && !gameView.winning_color && <span className="build-hint"> · {buildModeLabel(buildMode)} selected — choose a highlighted spot.</span>}
      </div>
      <div className="board-table">
        <PlayerScoreboard view={gameView} players={gamePlayers} humanName={humanName} spectator={simulationMode}/>
        <BoardPreview
          tiles={gameView.tiles} nodes={gameView.nodes} edges={gameView.edges}
          actions={gameView.winning_color || simulationMode ? [] : gameView.current_playable_actions}
          buildMode={buildMode} robberCoordinate={gameView.robber_coordinate}
          busy={loading || Boolean(gameView.winning_color)}
          onNodeClick={(id) => { const action = actionForNode(id); if (action) void submitAction(action); }}
          onEdgeClick={(id) => { const action = actionForEdge(id); if (action) void submitAction(action); }}
          onTileClick={(coordinate) => { const action = actionForTile(coordinate); if (action) void submitAction(action); }}
        />
      </div>
      {!simulationMode && <div className="player-hand">
        {resourcesFor(gameView).map(([resource, count]) => <span key={resource}><i className={`resource-swatch ${resource.toLowerCase()}`}/>{resource} <b>{count}</b></span>)}
      </div>}
      {!gameView.winning_color && !simulationMode && <BuildControls actions={gameView.current_playable_actions} selected={buildMode} disabled={loading} onSelect={(mode) => setBuildMode((current) => current === mode ? null : mode)}/>}
      {["DECIDE_TRADE", "DECIDE_ACCEPTEES"].includes(gameView.current_prompt) && !simulationMode && <TradeOfferPanel view={gameView}/>}
      <div className="game-controls">
        {gameView.winning_color && <button className="new-game-button" onClick={() => {
          pauseSimulation(); sessionStorage.removeItem("settlers-current-game"); setGameId(""); setGameView(null); setBuildMode(null); setSimulationMode(false); setError(""); setScreen("setup");
        }}>Set up another game <ArrowRight size={15}/></button>}
        {!gameView.winning_color && !simulationMode && <>
          {availableButtons(gameView).map((action) => <button key={`${action[1]}-${JSON.stringify(action[2])}`} disabled={loading} onClick={() => void submitAction(action)}>{buttonLabel(action)}</button>)}
          {maritimeTrades.length > 0 && <details className="trade-menu"><summary>Maritime trade options ({maritimeTrades.length})</summary><div>{maritimeTrades.map((action) => <button key={JSON.stringify(action[2])} disabled={loading} onClick={() => void submitAction(action)}>{tradeLabel(action)}</button>)}</div></details>}
        </>}
        {!gameView.winning_color && simulationMode && loading && <span className="thinking"><LoaderCircle className="spin" size={15}/> Advancing AI turn…</span>}
        {loading && !simulationMode && <span className="thinking"><LoaderCircle className="spin" size={15}/> Resolving turns…</span>}
      </div>
      {error && <p className="error-message">{error}</p>}
      <div className="board-legend"><span><i className="legend-token red"/> 6 &amp; 8 · highest production</span><span><i className="legend-port"/> Coastal harbors</span><span><i className="legend-dot"/> Desert</span><span><i className="legend-settlement"/> Settlement</span><span><i className="legend-city"/> City</span></div>
      <div className="next-step"><div><b>{gameView.winning_color ? "Game complete" : simulationMode ? `${gamePlayers.length} AI players` : "Your table"}</b><small>{gameView.winning_color ? "Set up another game to play again." : simulationMode ? gamePlayers.map((player) => player.name).join(" · ") : "Choose a build option or click one of its highlighted spots on the board."}</small></div><span className="you-badge">{gameView.winning_color ? "GAME COMPLETE" : `${gameView.current_playable_actions.length} LEGAL MOVES`}</span></div>
      </div> : error ? <div className="loading-board game-load-error"><p>{error}</p><button onClick={() => { pauseSimulation(); sessionStorage.removeItem("settlers-current-game"); setGameId(""); setError(""); setSimulationMode(false); setScreen("home"); }}>Start a new game</button></div> : <div className="loading-board"><LoaderCircle className="spin"/> Drawing the island…</div>}
    </section> : screen === "home" ? <>
      <section className="hero" id="top">
        <div className="hero-copy">
          <div className="eyebrow"><span/> A NEW SHORE. A NEW STORY.</div>
          <h1>Find your place<br/>in a <em>new world.</em></h1>
          <p className="hero-lede">Settle a quiet island, build a thriving home, and see if your plans can outwit the table.</p>
          <div className="hero-actions"><button className="primary-button" onClick={openHumanSetup}>Begin your settlement <ArrowRight size={17}/></button><button className="watch-link" onClick={openSpectatorSetup}><Eye size={19}/><span><b>Watch an AI match</b><small>Choose 2–4 players and their models</small></span><ArrowRight size={17}/></button></div>
          <div className="hero-footnote"><span className="avatar-stack"><i>♟</i><i>♟</i><i>♟</i></span><span>Play solo against strategic AI<br/><b>2–4 players · One island to share</b></span></div>
        </div>
        <div className="island-art" aria-label="Illustration of a Catan island with fields, forest, hills, and mountains">
          <div className="sun"/><div className="bird bird-one">⌁</div><div className="bird bird-two">⌁</div>
          <div className="island-ring"><div className="island-center"><span className="ridge ridge-a"/><span className="ridge ridge-b"/><span className="pine pine-a"/><span className="pine pine-b"/><span className="pine pine-c"/><span className="home-house"><b/><i/></span><span className="field field-a"/><span className="field field-b"/><span className="coast"/></div></div>
          <div className="art-label label-forest"><span/> WOODLANDS</div><div className="art-label label-harbor"><Ship size={14}/> THE EASTERN SHORE</div><div className="art-caption">A land of plenty,<br/>if you know where to look.</div>
        </div>
        <div className="hero-bottom"><span>EST. ON THE ISLAND</span><div/><span>ROLL · TRADE · BUILD</span><div/><span>PLAY YOUR WAY</span></div>
      </section>
      <section className="intro-strip" id="how-it-works"><div><Sparkles size={19}/><span><b>Thoughtful AI opponents</b><small>Choose who joins your table</small></span></div><div><Leaf size={19}/><span><b>A fresh board every game</b><small>Fairly placed numbers and ports</small></span></div><div><Swords size={19}/><span><b>Your own strategy</b><small>Every game unfolds differently</small></span></div></section>
      <section className="below-fold" id="about"><span className="eyebrow">A SMALL ISLAND. BIG DECISIONS.</span><h2>Every road begins<br/>with a choice.</h2><p>Gather what the island gives you. Find a harbor. Build toward the places that matter. Then see what the dice have in store.</p><button className="outline-button" onClick={openHumanSetup}>Choose your table <ArrowRight size={16}/></button></section>
    </> : <section className="setup-page">
      <button className="back-link" onClick={() => setScreen("home")}><ArrowLeft size={16}/> Back to the island</button>
      <div className="setup-heading"><div className="eyebrow"><span/> {spectatorSetup ? "SET UP A SPECTATOR MATCH" : "PREPARE YOUR TABLE"}</div><h1>{spectatorSetup ? <>Which AIs will <em>play?</em></> : <>Who’s joining <em>you?</em></>}</h1><p>{spectatorSetup ? "Choose 2–4 AI players and select a model for every seat." : "Choose your table, then decide which minds you’d like to meet across the board."}</p></div>
      <div className="setup-grid"><div className="setup-main">
        <div className="panel count-panel"><div className="section-title"><span className="step-number">01</span><div><h2>Choose your table</h2><p>How many settlers will share the island?</p></div></div><div className="count-options">{[2,3,4].map((count) => <button key={count} onClick={() => setCount(count)} className={`count-option ${seats.length === count ? "active" : ""}`}><Users size={19}/><b>{count}</b><small>PLAYERS</small>{seats.length === count && <Check className="check" size={16}/>}</button>)}</div></div>
        <div className="panel players-panel"><div className="section-title"><span className="step-number">02</span><div><h2>Set the table</h2><p>{spectatorSetup ? "Choose a model for each AI seat." : "You’ll play as the first seat. Choose an AI opponent for each other seat."}</p></div></div><div className="seat-list">{seats.map((seat, index) => <div className="seat-row" key={index}><div className="seat-color" style={{ background: tones[index] }}>{seat.kind === "human" ? "Y" : index + 1}</div><div className="seat-info"><b>{seat.kind === "human" ? humanName.trim() || "Your seat" : `Player ${index + 1}`}</b><small>{seat.kind === "human" ? "RED · Human player" : `AI · ${players.find((player) => player.key === seat.aiKey)?.name ?? "Opponent"}`}</small></div>{seat.kind === "human" ? <label className="player-name-field"><span>Your name</span><input aria-label="Your player name" value={humanName} maxLength={24} onChange={(event) => { setHumanName(event.target.value); sessionStorage.setItem("settlers-player-name", event.target.value); }}/></label> : <label className="select-wrap"><span className="sr-only">Choose AI for player {index + 1}</span><select value={seat.aiKey} onChange={(event) => setSeats((current) => current.map((s, i) => i === index ? { ...s, aiKey: event.target.value } : s))}>{aiPlayers.map((player) => <option key={player.key} value={player.key}>{player.name}</option>)}</select><ChevronDown size={16}/></label>}</div>)}</div><button className="small-add" onClick={() => setCount(Math.min(4, seats.length + 1))} disabled={seats.length === 4}>+ ADD A SEAT</button></div>
        <div className="panel rules-panel"><div className="section-title"><span className="step-number">03</span><div><h2>The island</h2><p>A balanced classic layout, ready to explore.</p></div></div><div className="rules-row"><div className="mini-map">{[0,1,2,3,4,5,6].map((n) => <i key={n} className={`mini-hex h${n}`}>{[5,2,6,3,8,10,9][n]}</i>)}</div><div><b>Classic Catan board</b><small>Number tokens follow the official spiral, keeping 6 and 8 off neighboring hexes. Harbors ring the coast.</small></div><span className="included"><Check size={13}/> INCLUDED</span></div></div>
      </div><aside className="setup-aside"><div className="island-card"><div className="aside-art"><div className="aside-sun"/><div className="aside-mountain"/><span className="aside-pine p1"/><span className="aside-pine p2"/><span className="aside-house"/><span className="aside-sea"/></div><div className="island-card-body"><span className="eyebrow">{spectatorSetup ? "SPECTATOR MATCH" : "YOUR ADVENTURE AWAITS"}</span><h3>{spectatorSetup ? <>Watch them<br/>play the island.</> : <>A new world<br/>is within reach.</>}</h3><p>{spectatorSetup ? "The AIs take every turn while you follow the board and model names." : "Gather your friends, build with care, and let the dice choose their own path."}</p><div className="summary-line"><Users size={15}/>{seats.length} PLAYERS <span>·</span> CLASSIC BOARD</div><button onClick={spectatorSetup ? startSimulation : startGame} disabled={loading} className="primary-button start-button">{loading ? <><LoaderCircle className="spin" size={17}/> Preparing island…</> : <>{spectatorSetup ? "Start AI match" : "Set sail"} <ArrowRight size={17}/></>}</button>{error && <p className="error-message">{error}</p>}<small className="server-note">A local game server is needed to begin.</small></div></div></aside></div>
    </section>}
    <footer><a className="brand footer-brand" href="#top"><span className="brand-mark"><Compass size={17}/></span><span>SETTLERS<small>CATAN AI PROJECT</small></span></a><span>Made for curious minds and would-be settlers.</span><span>© 2026 · BYU–IDAHO CS 499</span></footer>
  </main>;
}

function instructionFor(prompt: string, color: string) {
  if (prompt === "BUILD_INITIAL_SETTLEMENT") return "You’re playing as RED. Choose a highlighted intersection to place your first settlement.";
  if (prompt === "BUILD_INITIAL_ROAD") return "Choose a highlighted road connected to your new settlement.";
  if (prompt === "MOVE_ROBBER") return "Choose a highlighted land tile to move the robber.";
  if (prompt === "DISCARD") return "Choose the cards you want to discard.";
  if (prompt === "DECIDE_TRADE" || prompt === "DECIDE_ACCEPTEES") return "Respond to the trade offer below.";
  if (prompt === "PLAY_TURN") return color === "RED" ? "Roll to collect resources. Then build, trade, or end your turn." : `${color} is taking a turn.`;
  return "Choose one of the highlighted legal moves.";
}

function gameTitle(prompt: string) {
  if (prompt === "BUILD_INITIAL_SETTLEMENT") return "Choose your first settlement.";
  if (prompt === "BUILD_INITIAL_ROAD") return "Connect your first road.";
  if (prompt === "MOVE_ROBBER") return "Move the robber.";
  if (prompt === "DISCARD") return "Choose cards to discard.";
  if (prompt === "DECIDE_TRADE" || prompt === "DECIDE_ACCEPTEES") return "A trade is on the table.";
  if (prompt === "PLAY_TURN") return "Your turn on the island.";
  return "Make your next move.";
}

function buildModeLabel(mode: "BUILD_ROAD" | "BUILD_SETTLEMENT" | "BUILD_CITY") {
  return mode === "BUILD_CITY" ? "Build city" : mode === "BUILD_SETTLEMENT" ? "Build settlement" : "Build road";
}

function BuildControls({ actions, selected, disabled, onSelect }: {
  actions: GameAction[];
  selected: "BUILD_ROAD" | "BUILD_SETTLEMENT" | "BUILD_CITY" | null;
  disabled: boolean;
  onSelect: (mode: "BUILD_ROAD" | "BUILD_SETTLEMENT" | "BUILD_CITY") => void;
}) {
  const builds = (["BUILD_ROAD", "BUILD_SETTLEMENT", "BUILD_CITY"] as const)
    .map((type) => [type, actions.filter((action) => action[1] === type)] as const)
    .filter(([, legal]) => legal.length > 0);
  if (!builds.length) return null;
  return <div className="build-controls" aria-label="Build options">
    <span className="build-controls-label">BUILD</span>
    {builds.map(([type, legal]) => <button key={type} type="button" aria-pressed={selected === type} className={selected === type ? "selected" : ""} disabled={disabled} onClick={() => onSelect(type)}>
      {buildModeLabel(type)} <span>{legal.length}</span>
    </button>)}
    {selected && <button type="button" className="clear-build-mode" disabled={disabled} onClick={() => onSelect(selected)}>Clear</button>}
  </div>;
}

function PlayerScoreboard({ view, players, humanName, spectator = false }: { view: GameView; players: GamePlayer[]; humanName: string; spectator?: boolean }) {
  return <div className="player-scoreboard" aria-label="Player scores">
    {view.colors.map((color, index) => {
      const prefix = `P${index}_`;
      const points = Number(view.player_state[`${prefix}VICTORY_POINTS`] ?? 0);
      const longestRoad = Boolean(view.player_state[`${prefix}HAS_ROAD`]);
      const largestArmy = Boolean(view.player_state[`${prefix}HAS_ARMY`]);
      const roadLength = Number(view.longest_roads_by_player?.[color] ?? view.player_state[`${prefix}LONGEST_ROAD_LENGTH`] ?? 0);
      const armySize = Number(view.player_state[`${prefix}PLAYED_KNIGHT`] ?? 0);
      const current = !view.winning_color && view.current_color === color;
      const winner = view.winning_color === color;
      const player = players.find((entry) => entry.color === color);
      const finalPoints = view.winning_color && player?.final_victory_points != null ? player.final_victory_points : null;
      const finalVpCards = view.winning_color && player?.final_victory_point_cards != null ? player.final_victory_point_cards : null;
      const displayedPoints = finalPoints ?? points;
      const adaptiveProfile = player?.key === "ADAPTIVE_AI" ? view.player_state[`${prefix}ADAPTIVE_PROFILE`] : null;
      const adaptiveReason = player?.key === "ADAPTIVE_AI" ? view.player_state[`${prefix}ADAPTIVE_REASON`] : null;
      const adaptiveLabel = typeof adaptiveProfile === "string" ? adaptiveProfileNames[adaptiveProfile] ?? adaptiveProfile : null;
      const playerName = player?.is_bot ? player.name : color === "RED" && !spectator ? humanName.trim() || "Player" : "Human player";
      const seatLabel = winner ? "WINNER" : current ? !spectator && color === "RED" ? "YOU · TURN" : "TURN" : !spectator && color === "RED" ? "YOU" : `PLAYER ${index + 1}`;
      return <article key={color} className={`score-card score-corner-${index + 1}${current ? " is-current" : ""}${winner ? " is-winner" : ""}`} style={{ borderLeftColor: colorTones[color] ?? tones[index % tones.length] }} aria-label={`${color}, ${playerName}: ${displayedPoints} ${finalPoints == null ? "public" : "final"} victory points${finalVpCards != null ? `, ${finalVpCards} hidden victory point cards revealed` : ""}${adaptiveLabel ? `, adaptive strategy ${adaptiveLabel}` : ""}${longestRoad ? ", longest road worth 2 points" : ""}${largestArmy ? ", largest army worth 2 points" : ""}`}>
        <div className="score-card-heading"><span className="player-color-dot" style={{ backgroundColor: colorTones[color] ?? tones[index % tones.length] }}/><strong>{color}</strong><span>{seatLabel}</span></div>
        <div className="score-model-name" title={playerName}>{playerName}</div>
        {adaptiveLabel && <div className="score-strategy" title={typeof adaptiveReason === "string" ? adaptiveReason : "Adaptive Catan AI selects a profile from the current game state."}>Strategy · {adaptiveLabel}</div>}
        <div className="score-card-points"><b>{displayedPoints}</b><span>{finalPoints == null ? "PUBLIC VP" : "FINAL VP"}</span></div>
        {(longestRoad || largestArmy || finalVpCards != null) && <div className="score-awards">{longestRoad && <span className="award-tag road-award"><span>Longest Road <b>+2 VP</b></span><small>{roadLength} roads</small></span>}{largestArmy && <span className="award-tag army-award"><span>Largest Army <b>+2 VP</b></span><small>{armySize} knights</small></span>}{finalVpCards != null && <span className="award-tag vp-award"><span>Victory Point Cards <b>+{finalVpCards} VP</b></span><small>{finalVpCards === 0 ? "No hidden cards" : `${finalVpCards} card${finalVpCards === 1 ? "" : "s"} revealed`}</small></span>}</div>}
      </article>;
    })}
  </div>;
}

function resourcesFor(view: GameView): Array<[string, number]> {
  const playerIndex = view.colors.indexOf("RED");
  if (playerIndex < 0) return [];
  return ["WOOD", "BRICK", "SHEEP", "WHEAT", "ORE"].map((resource) => [resource, Number(view.player_state[`P${playerIndex}_${resource}_IN_HAND`] ?? 0)] as [string, number]);
}

function availableButtons(view: GameView): GameAction[] {
  const supported = new Set(["ROLL", "END_TURN", "BUY_DEVELOPMENT_CARD", "PLAY_KNIGHT_CARD", "PLAY_ROAD_BUILDING", "PLAY_MONOPOLY", "PLAY_YEAR_OF_PLENTY", "DISCARD_RESOURCE", "ACCEPT_TRADE", "REJECT_TRADE", "CANCEL_TRADE", "CONFIRM_TRADE"]);
  return view.current_playable_actions.filter((action) => supported.has(action[1]));
}

function tradeLabel(action: GameAction) {
  const offer = action[2] as Array<string | null>;
  const given = offer.slice(0, 4).filter((resource): resource is string => resource !== null);
  return `${given.length} ${given[0]} → ${offer[4]}`;
}

function TradeOfferPanel({ view }: { view: GameView }) {
  const trade = view.current_trade ?? [];
  if (trade.length < 11) return null;
  const resources = ["WOOD", "BRICK", "SHEEP", "WHEAT", "ORE"];
  const proposer = view.colors[trade[10]] ?? "Opponent";
  const give = trade.slice(0, 5) as number[];
  const ask = trade.slice(5, 10) as number[];
  const canAccept = view.current_playable_actions.some((action) => action[1] === "ACCEPT_TRADE");
  const responderIndex = view.colors.indexOf(view.current_color);
  const hand = resources.map((resource) => Number(view.player_state[`P${responderIndex}_${resource}_IN_HAND`] ?? 0));
  const shortfalls = ask.flatMap((count, index) => count > hand[index]
    ? [`${count} ${resources[index]} requested; you have ${hand[index]}`]
    : []);
  const acceptees = view.current_playable_actions
    .filter((action) => action[1] === "CONFIRM_TRADE" && Array.isArray(action[2]))
    .map((action) => view.colors[Number((action[2] as unknown[])[10])] ?? "A player");
  const chips = (counts: number[]) => resources.flatMap((resource, index) => counts[index] > 0
    ? [<span className="trade-resource" key={resource}><i className={`resource-swatch ${resource.toLowerCase()}`}/><b>{counts[index]}</b> {resource}</span>]
    : []);

  return <section className="trade-offer-card" aria-label="Trade offer details">
    <div className="trade-offer-heading"><span className="trade-offer-icon"><ArrowRightLeft size={16}/></span><div><b>{proposer} proposes a trade</b><small>{view.current_prompt === "DECIDE_TRADE" ? "Review what you receive and give" : "Review the accepted offer"}</small></div></div>
    <div className="trade-exchange">
      <div className="trade-side trade-receive"><small>YOU RECEIVE</small><div>{chips(give).length ? chips(give) : <span className="trade-resource">Nothing</span>}</div></div>
      <ArrowRight size={18} className="trade-direction"/>
      <div className="trade-side trade-give"><small>YOU GIVE</small><div>{chips(ask).length ? chips(ask) : <span className="trade-resource">Nothing</span>}</div></div>
    </div>
    <p className="trade-offer-status">{view.current_prompt === "DECIDE_TRADE"
      ? canAccept ? "You have the requested cards. Accept or reject the table offer." : `Only Reject is available: ${shortfalls.join("; ") || "your hand cannot cover the requested cards"}. The offer is still open to the other players.`
      : acceptees.length ? `${acceptees.join(" and ")} accepted. Confirm the trade or cancel it.` : "No one accepted. Cancel to continue your turn."}</p>
  </section>;
}

function buttonLabel(action: GameAction) {
  switch (action[1]) {
    case "ROLL": return "Roll dice";
    case "END_TURN": return "End turn";
    case "BUY_DEVELOPMENT_CARD": return "Buy development card";
    case "PLAY_KNIGHT_CARD": return "Play Knight";
    case "PLAY_ROAD_BUILDING": return "Play Road Building";
    case "ACCEPT_TRADE": return "Accept trade";
    case "REJECT_TRADE": return "Reject trade";
    case "CANCEL_TRADE": return "Cancel trade";
    case "CONFIRM_TRADE": return "Confirm trade";
    case "DISCARD_RESOURCE": return `Discard ${String(action[2]).toLowerCase()}`;
    case "PLAY_MONOPOLY": return `Monopoly · ${String(action[2]).toLowerCase()}`;
    case "PLAY_YEAR_OF_PLENTY": return Array.isArray(action[2]) && action[2].length
      ? `Year of Plenty · ${(action[2] as string[]).join(" + ").toLowerCase()}`
      : "Play Year of Plenty";
    default: return action[1].replaceAll("_", " ");
  }
}

function BoardPreview({ tiles, nodes, edges, actions, buildMode, robberCoordinate, busy, onNodeClick, onEdgeClick, onTileClick }: {
  tiles: BoardTile[]; nodes: Record<string, GameNode>; edges: GameEdge[]; actions: GameAction[]; buildMode: "BUILD_ROAD" | "BUILD_SETTLEMENT" | "BUILD_CITY" | null; robberCoordinate: number[]; busy: boolean;
  onNodeClick: (id: number) => void; onEdgeClick: (id: [number, number]) => void; onTileClick: (coordinate: number[]) => void;
}) {
  const water = tiles.filter(({ tile }) => tile.type === "WATER");
  const land = tiles.filter(({ tile }) => tile.type === "RESOURCE_TILE" || tile.type === "DESERT");
  const ports = tiles.filter(({ tile }) => tile.type === "PORT");
  const points = (cx: number, cy: number, radius: number) => Array.from({ length: 6 }, (_, i) => { const angle = Math.PI / 180 * (60 * i - 30); return `${cx + radius * Math.cos(angle)},${cy + radius * Math.sin(angle)}`; }).join(" ");
  const coords = (coordinate: number[]) => { const q = coordinate[0], r = coordinate[2]; return [380 + 61 * (Math.sqrt(3) * q + Math.sqrt(3) / 2 * r), 330 + 61 * 1.5 * r]; };
  const nodeOffsets: Record<string, [number, number]> = { NORTH: [0,-61], NORTHEAST: [53,-30.5], SOUTHEAST: [53,30.5], SOUTH: [0,61], SOUTHWEST: [-53,30.5], NORTHWEST: [-53,-30.5] };
  const edgeEnds: Record<string, [string,string]> = { NORTHEAST: ["NORTH","NORTHEAST"], EAST: ["NORTHEAST","SOUTHEAST"], SOUTHEAST: ["SOUTHEAST","SOUTH"], SOUTHWEST: ["SOUTH","SOUTHWEST"], WEST: ["SOUTHWEST","NORTHWEST"], NORTHWEST: ["NORTHWEST","NORTH"] };
  const isNodeLegal = (id: number) => actions.some((action) => ["BUILD_SETTLEMENT","BUILD_CITY"].includes(action[1]) && action[2] === id && (!buildMode || action[1] === buildMode));
  const isEdgeLegal = (id: [number,number]) => (!buildMode || buildMode === "BUILD_ROAD") && actions.some((action) => action[1] === "BUILD_ROAD" && Array.isArray(action[2]) && [...action[2] as number[]].sort((a,b) => a-b).join(",") === [...id].sort((a,b) => a-b).join(","));
  const isRobberLegal = (coordinate: number[]) => actions.some((action) => action[1] === "MOVE_ROBBER" && Array.isArray(action[2]) && Array.isArray(action[2][0]) && (action[2][0] as number[]).join(",") === coordinate.join(","));
  return <svg className="board-svg" viewBox="0 0 760 660" role="group" aria-label="Catan board with numbered resource tiles and ports">
    {water.map(({ coordinate, tile }) => { const [x,y] = coords(coordinate); return <polygon key={`water-${tile.id ?? coordinate.join(",")}`} points={points(x,y,61)} fill="#c7dfe3" stroke="#f4eddc" strokeWidth="4"/>; })}
    {land.map(({ coordinate, tile }) => { const [x,y] = coords(coordinate); const isDesert = tile.type === "DESERT"; const robber = coordinate.join(",") === robberCoordinate.join(","); const target = isRobberLegal(coordinate); const label = `Move robber to ${isDesert ? "desert" : `${tile.resource?.toLowerCase() ?? "resource"} tile`} ${tile.number ?? ""}`.trim(); return <g key={`tile-${tile.id}`} onClick={() => target && !busy && onTileClick(coordinate)} onKeyDown={(event) => { if (target && !busy && (event.key === "Enter" || event.key === " ")) { event.preventDefault(); onTileClick(coordinate); } }} role={target ? "button" : undefined} tabIndex={target ? 0 : undefined} aria-label={target ? label : undefined} style={{ cursor: target ? "pointer" : "default" }}><polygon points={points(x,y,61)} fill={isDesert ? "#d9c99c" : resourceColors[tile.resource ?? ""] ?? "#a3b58c"} stroke={target ? "#49634d" : "#f4eddc"} strokeWidth={target ? 6 : 4}/>{tile.number != null && <g><circle cx={x} cy={y} r="22" fill="#fbf6e9" stroke={tile.number === 6 || tile.number === 8 ? "#a34f3c" : "#b8a77e"} strokeWidth="2"/><text x={x} y={y+6} textAnchor="middle" fontFamily="DM Sans, sans-serif" fontSize="17" fontWeight="700" fill={tile.number === 6 || tile.number === 8 ? "#a34f3c" : "#435444"}>{tile.number}</text></g>}{isDesert && <text x={x} y={y+4} textAnchor="middle" fontSize="9" letterSpacing="2" fill="#807354">DESERT</text>}{robber && <text x={x} y={y-32} textAnchor="middle" fontSize="15">♟</text>}</g>; })}
    {ports.map(({ coordinate, tile }) => { const [x,y] = coords(coordinate); const resource = tile.resource === "WOOD" ? "Wd" : tile.resource === "WHEAT" ? "Wh" : tile.resource?.slice(0,1) ?? "✦"; const labelColor = tile.resource === "WOOD" ? "#536f45" : tile.resource === "WHEAT" ? "#9b7938" : "#44675b"; const label = tile.resource ? `${tile.resource.toLowerCase()} 2:1 port` : "any resource 3:1 port"; return <g key={`port-${tile.id}`} aria-label={label}><polygon points={points(x,y,61)} fill="#d8e5dc" stroke="#f4eddc" strokeWidth="4"/><circle cx={x} cy={y} r="19" fill="#f8f5e8" stroke="#9bb0a2"/><text x={x} y={y-1} textAnchor="middle" fontSize={resource.length > 1 ? "9" : "10"} fontWeight="700" fill={labelColor}>{resource}</text><text x={x} y={y+10} textAnchor="middle" fontSize="7" fontWeight="700" fill="#44675b">{tile.resource ? "2:1" : "3:1"}</text></g>; })}
    {edges.map((edge) => { const [x,y] = coords(edge.tile_coordinate); const [start,end] = edgeEnds[edge.direction]; const [dx1,dy1] = nodeOffsets[start]; const [dx2,dy2] = nodeOffsets[end]; const legal = isEdgeLegal(edge.id); const colors: Record<string,string> = { RED: "#bd6547", BLUE: "#4d8190", ORANGE: "#e87524", WHITE: "#71865c" }; const label = `Build road between intersections ${edge.id[0]} and ${edge.id[1]}`; return <g key={`edge-${edge.id.join("-")}`}><line x1={x+dx1} y1={y+dy1} x2={x+dx2} y2={y+dy2} stroke={edge.color ? colors[edge.color] : legal ? "#49634d" : "#f4eddc"} strokeWidth={edge.color ? 8 : legal ? 6 : 3} strokeLinecap="round" opacity={edge.color || legal ? 1 : .45}/>{legal && <circle cx={x+(dx1+dx2)/2} cy={y+(dy1+dy2)/2} r="12" fill="transparent" pointerEvents="all" style={{ cursor: "pointer" }} role="button" tabIndex={0} aria-label={label} onKeyDown={(event) => { if (!busy && (event.key === "Enter" || event.key === " ")) { event.preventDefault(); onEdgeClick(edge.id); } }} onClick={() => !busy && onEdgeClick(edge.id)}/>}</g>; })}
    {Object.values(nodes).map((node) => { const legal = isNodeLegal(node.id); if (!legal && !node.building) return null; const [x,y] = coords(node.tile_coordinate); const [dx,dy] = nodeOffsets[node.direction]; const colors: Record<string,string> = { RED: "#bd6547", BLUE: "#4d8190", ORANGE: "#e87524", WHITE: "#71865c" }; const nodeAction = actions.find((action) => action[2] === node.id && ["BUILD_SETTLEMENT","BUILD_CITY"].includes(action[1]) && (!buildMode || action[1] === buildMode)); const label = nodeAction?.[1] === "BUILD_CITY" ? `Upgrade settlement at intersection ${node.id} to a city` : `Build settlement at intersection ${node.id}`; const pieceColor = node.color ? colors[node.color] : "#fbf6e9"; const outline = node.color ? "#f8f1dd" : "#49634d"; return <g key={`node-${node.id}`} style={{ cursor: legal ? "pointer" : "default" }} role={legal ? "button" : undefined} tabIndex={legal ? 0 : undefined} aria-label={legal ? label : undefined} onKeyDown={(event) => { if (legal && !busy && (event.key === "Enter" || event.key === " ")) { event.preventDefault(); onNodeClick(node.id); } }} onClick={() => legal && !busy && onNodeClick(node.id)}>{node.building === "CITY" ? <rect x={x+dx-9} y={y+dy-9} width={18} height={18} rx={2} fill={pieceColor} stroke={outline} strokeWidth={2}/> : <circle cx={x+dx} cy={y+dy} r={node.building === "SETTLEMENT" ? 7 : 6} fill={pieceColor} stroke={outline} strokeWidth={2}/>}</g>; })}
  </svg>;
}

export default App;
