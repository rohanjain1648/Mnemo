import { Link } from "react-router-dom";
import { useMnemo } from "../lib/useMnemo.js";
import Graph3D from "../components/Graph3D.jsx";
import {
  TopBar, Conversation, Composer, MemoryProfile, ContextPanel, AskBox, ActionBar, Toasts,
} from "../components/StudioPanels.jsx";

export default function Studio() {
  const { state, toasts, dismissToast, pushToast, actions } = useMnemo();

  return (
    <div className="studio">
      <div className="studio-aurora" />

      <div className="studio-topwrap">
        <Link to="/" className="home-btn" title="Back to landing">←</Link>
        <TopBar state={state} />
      </div>

      <main className="grid">
        <section className="col glass">
          <Conversation messages={state.messages} title={state.sessionTitle} />
          <Composer actions={actions} />
        </section>

        <section className="col glass">
          <MemoryProfile state={state} />
        </section>

        <section className="col glass">
          <div className="col-head">
            <h2>Memory graph · 3D</h2>
            <span className="muted">hybrid graph + vector</span>
          </div>
          <Graph3D graph={state.graph} />
          <ContextPanel context={state.context} />
          <AskBox state={state} actions={actions} />
        </section>
      </main>

      <ActionBar actions={actions} archive={state.archive} pushToast={pushToast} />
      <Toasts toasts={toasts} dismiss={dismissToast} />
    </div>
  );
}
