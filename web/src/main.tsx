import React from "react";
import { Component, type ErrorInfo, type ReactNode } from "react";
import ReactDOM from "react-dom/client";
import App from "./App";
import "./style.css";
import "./game.css";

class AppErrorBoundary extends Component<{ children: ReactNode }, { message: string | null }> {
  state = { message: null as string | null };

  static getDerivedStateFromError(error: Error) {
    return { message: error.message || String(error) };
  }

  componentDidCatch(error: Error, info: ErrorInfo) {
    console.error("Catan game screen crashed", error, info.componentStack);
  }

  render() {
    if (this.state.message) {
      return <main style={{ maxWidth: 680, margin: "12vh auto", padding: 28, color: "#263b31", fontFamily: "sans-serif" }}>
        <p style={{ color: "#9b7047", letterSpacing: ".12em", fontSize: 11, fontWeight: 700 }}>GAME SCREEN ERROR</p>
        <h1 style={{ fontFamily: "Georgia,serif" }}>The island view hit a snag.</h1>
        <p>The game state should still be saved. Reload to return to the table.</p>
        <pre style={{ whiteSpace: "pre-wrap", padding: 14, background: "#eee8da", fontSize: 12 }}>{this.state.message}</pre>
        <button onClick={() => window.location.reload()} style={{ padding: "12px 18px", background: "#49634d", color: "white", border: 0 }}>Reload game</button>
      </main>;
    }
    return this.props.children;
  }
}

ReactDOM.createRoot(document.getElementById("root")!).render(
  <React.StrictMode><AppErrorBoundary><App /></AppErrorBoundary></React.StrictMode>,
);
