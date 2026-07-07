import { useEffect, useRef, useState } from "react";
import { motion, AnimatePresence } from "framer-motion";

const OPS = ["remember", "recall", "improve", "forget"];

const MEM = {
  preference: { c: "#a78bff", ic: "★" },
  constraint: { c: "#fb7185", ic: "⛔" },
  goal:       { c: "#34d399", ic: "◎" },
  fact:       { c: "#94a0c0", ic: "•" },
  decision:   { c: "#60a5fa", ic: "◆" },
  event:      { c: "#fbbf24", ic: "◷" },
  profile:    { c: "#22d3ee", ic: "◕" },
};
const memMeta = (t) => MEM[t] || MEM.fact;

/* ------------------------------------------------------------------ TopBar */
export function TopBar({ state }) {
  const now = Date.now();
  return (
    <header className="topbar glass">
      <div className="brand">
        <div className="logo">◉</div>
        <div>
          <div className="brand-name">Mnemo</div>
          <div className="brand-sub">
            memory agent · <b>Qwen</b> on <b>Alibaba Cloud</b> + <b>Cognee</b>
          </div>
        </div>
      </div>

      <div className="ops">
        {OPS.map((op) => {
          const active = state.ops[op] && now - state.ops[op] < 1400;
          return (
            <div key={op} className={"op-pill" + (active ? " active" : "")}>
              <span className="dot" />
              {op}
            </div>
          );
        })}
      </div>

      <div className="status">
        <span className={"chip " + (state.memoryAvailable ? "chip-good" : "chip-warn")}>
          memory: {state.memoryMode}
        </span>
        <span className={"chip " + (state.qwenReady ? "chip-good" : "chip-warn")}>
          qwen: {state.qwenReady ? "live" : "heuristic"}
        </span>
        <span className="chip" title={state.alibaba?.base_url}>
          {state.alibaba?.region || "alibaba"}
        </span>
        <span className={"chip " + (state.connected ? "chip-good" : "chip-bad")}>
          {state.connected ? "live" : "offline"}
        </span>
      </div>
    </header>
  );
}

/* ------------------------------------------------------------ Conversation */
export function Conversation({ messages, title }) {
  const boxRef = useRef();
  useEffect(() => {
    boxRef.current?.scrollTo({ top: boxRef.current.scrollHeight, behavior: "smooth" });
  }, [messages.length]);

  return (
    <>
      <div className="col-head">
        <h2>Conversation</h2>
        <span className="muted">{title}</span>
      </div>
      <div className="transcript" ref={boxRef}>
        <AnimatePresence initial={false}>
          {messages.map((m) => (
            <motion.div
              key={m.id}
              layout
              initial={{ opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
              className={"bubble" + (m.role === "agent" ? " agent" : "") + (m.redacted ? " redacted" : "")}
            >
              <div className="who">
                <span>{m.role === "agent" ? "◉ Mnemo" : m.speaker}</span>
                <span className="t">
                  {new Date(m.ts * 1000).toLocaleTimeString([], {
                    hour: "2-digit", minute: "2-digit", second: "2-digit",
                  })}
                </span>
              </div>
              <div className="said">{m.text}</div>
            </motion.div>
          ))}
        </AnimatePresence>
        {!messages.length && <div className="empty">Say hi to Mnemo, or hit “Play demo”…</div>}
      </div>
    </>
  );
}

/* ---------------------------------------------------------------- Composer */
export function Composer({ actions }) {
  const [speaker, setSpeaker] = useState("You");
  const [text, setText] = useState("");
  const send = () => {
    if (!text.trim()) return;
    actions.send(speaker || "You", text.trim());
    setText("");
  };
  return (
    <div className="composer">
      <div className="composer-row">
        <input
          className="speaker-in"
          value={speaker}
          onChange={(e) => { setSpeaker(e.target.value); actions.setSpeaker(e.target.value); }}
          placeholder="You"
        />
        {actions.micSupported && (
          <button
            className={"btn btn-mic" + (actions.micOn ? " live" : "")}
            onClick={actions.toggleMic}
            title="Speak (Web Speech API)"
          >
            🎙
          </button>
        )}
      </div>
      <div className="composer-row">
        <input
          className="utter-in"
          value={text}
          onChange={(e) => setText(e.target.value)}
          onKeyDown={(e) => e.key === "Enter" && send()}
          placeholder="Tell Mnemo something, or ask it… (Enter)"
        />
        <button className="btn btn-primary" onClick={send}>Send</button>
      </div>
      <button className="btn btn-demo" onClick={actions.playDemo}>▶ Play demo</button>
    </div>
  );
}

/* ---------------------------------------------------------- MemoryProfile */
export function MemoryProfile({ state }) {
  const active = state.memories.filter((m) => !m.superseded_by && !m.redacted);
  const superseded = state.memories.filter((m) => m.superseded_by && !m.redacted);
  const sorted = [...active].sort((a, b) => (b.importance || 0) - (a.importance || 0));

  return (
    <>
      <div className="col-head">
        <h2>Memory profile</h2>
        <span className="muted">what Mnemo knows about you</span>
      </div>

      <div className="stat-row">
        <Stat n={state.stats.memories} l="memories" />
        <Stat n={state.stats.preferences} l="preferences" />
        <Stat n={state.stats.constraints} l="constraints" />
        <Stat n={state.stats.superseded} l="forgotten" alert />
      </div>

      <div className="subhead">⟲ Superseded — forgotten as outdated</div>
      <div className="cards">
        <AnimatePresence initial={false}>
          {state.supersessions.map((s) => (
            <motion.div
              key={s.id}
              layout
              initial={{ opacity: 0, scale: 0.96 }}
              animate={{ opacity: 1, scale: 1 }}
              className="card contra-card"
            >
              <div className="contra-head">
                ⟲ {s.subject}
                <span className="contra-sev">{Math.round(s.confidence * 100)}%</span>
              </div>
              <div className="contra-line">
                <span className="tag">OUTDATED</span><s>{s.old_statement}</s>
              </div>
              <div className="contra-line">
                <span className="tag">NOW</span>{s.new_statement}
              </div>
              <div className="contra-reason">↳ {s.reason}</div>
            </motion.div>
          ))}
        </AnimatePresence>
        {!state.supersessions.length && (
          <div className="empty">Nothing outdated yet — Mnemo keeps memory fresh.</div>
        )}
      </div>

      <div className="subhead">🧠 What Mnemo remembers</div>
      <div className="cards small">
        <AnimatePresence initial={false}>
          {sorted.map((m) => (
            <motion.div
              key={m.id}
              layout
              initial={{ opacity: 0, x: -8 }}
              animate={{ opacity: 1, x: 0 }}
              className="card commit-card"
            >
              <span className="ic" style={{ color: memMeta(m.type).c }}>{memMeta(m.type).ic}</span>
              <div>
                <span className="mem-type" style={{ color: memMeta(m.type).c }}>{m.type}</span>
                {" · "}{m.statement}
                {m.value && <b> ({m.value})</b>}
                <span className="mem-imp" title="importance">
                  {" "}{"▍".repeat(Math.max(1, Math.round((m.importance || 0.5) * 5)))}
                </span>
              </div>
            </motion.div>
          ))}
        </AnimatePresence>
        {!sorted.length && <div className="empty">No memories captured yet.</div>}
      </div>
    </>
  );
}

function Stat({ n, l, alert }) {
  return (
    <div className={"stat" + (alert ? " stat-alert" : "")}>
      <b>{n}</b>
      <span>{l}</span>
    </div>
  );
}

/* ------------------------------------------------------------ ContextPanel */
export function ContextPanel({ context }) {
  const mems = context?.memories || [];
  return (
    <>
      <div className="subhead">
        ⊹ Recalled into context
        <span className="muted" style={{ float: "right", fontWeight: 400 }}>
          {mems.length ? `${mems.length} critical memories` : "limited window"}
        </span>
      </div>
      <div className="ctx">
        {mems.map((m) => (
          <span key={m.id} className="ctx-chip" style={{ "--mc": memMeta(m.type).c }}>
            <i style={{ background: memMeta(m.type).c }} />
            {m.value || m.statement.slice(0, 34)}
          </span>
        ))}
        {!mems.length && (
          <div className="empty">
            The memories Mnemo loads to answer will show here — only the most relevant fit the window.
          </div>
        )}
      </div>
    </>
  );
}

/* --------------------------------------------------------------- AskBox */
export function AskBox({ state, actions }) {
  const [q, setQ] = useState("");
  const ask = () => { if (q.trim()) actions.ask(q.trim()); };
  return (
    <>
      <div className="subhead">Ask about yourself</div>
      <div className="ask">
        <input
          className="utter-in"
          value={q}
          onChange={(e) => setQ(e.target.value)}
          onKeyDown={(e) => e.key === "Enter" && ask()}
          placeholder="e.g. What are my food preferences?"
        />
        <button className="btn btn-primary" onClick={ask}>Ask</button>
      </div>
      <div className={"answer" + (state.answer || state.asking ? " show" : "")}>
        {state.asking ? "…recalling" : state.answer}
      </div>
    </>
  );
}

/* ------------------------------------------------------------- ActionBar */
export function ActionBar({ actions, archive, pushToast }) {
  return (
    <footer className="actionbar glass">
      <button className="btn btn-ghost" onClick={actions.forget}>🙈 Off the record · forget()</button>
      <button className="btn btn-ghost" onClick={actions.endSession}>🎓 End session · improve()</button>
      <button className="btn btn-ghost" onClick={actions.newSession}>＋ New session</button>
      <div className="spacer" />
      <div className="archive">
        {archive.map((a) => (
          <div
            key={a.session_id}
            className="ar"
            title={a.summary}
            onClick={() => pushToast(`<b>${a.title}</b><br>${a.summary || "no summary"}`)}
          >
            ↺ {a.title || a.session_id}
          </div>
        ))}
      </div>
    </footer>
  );
}

/* ---------------------------------------------------------------- Toasts */
export function Toasts({ toasts, dismiss }) {
  return (
    <div className="toasts">
      <AnimatePresence>
        {toasts.map((t) => (
          <motion.div
            key={t.id}
            initial={{ opacity: 0, x: 40 }}
            animate={{ opacity: 1, x: 0 }}
            exit={{ opacity: 0, x: 40 }}
            className={"toast " + t.kind}
            onClick={() => dismiss(t.id)}
            dangerouslySetInnerHTML={{ __html: t.html }}
          />
        ))}
      </AnimatePresence>
    </div>
  );
}
