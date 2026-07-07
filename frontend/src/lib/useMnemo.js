import { useCallback, useEffect, useReducer, useRef, useState } from "react";

/* ------------------------------------------------------------------ api */
const post = (path, body) =>
  fetch(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: body ? JSON.stringify(body) : undefined,
  }).then((r) => r.json());

/* ------------------------------------------------------------------ state */
const initial = {
  connected: false,
  memoryMode: "…",
  memoryAvailable: false,
  qwenReady: false,
  alibaba: { provider: "Alibaba Cloud Model Studio", region: "…", reasoning_model: "qwen-plus" },
  sessionTitle: "—",
  stats: { memories: 0, preferences: 0, constraints: 0, superseded: 0, messages: 0 },
  messages: [],
  memories: [],
  supersessions: [],
  graph: { nodes: [], edges: [] },
  archive: [],
  context: { query: "", memories: [] },
  answer: "",
  asking: false,
  ops: {}, // {remember: ts, recall: ts, ...}
};

function reducer(s, a) {
  switch (a.type) {
    case "CONNECTED":
      return { ...s, connected: a.value };
    case "SNAPSHOT": {
      const d = a.data;
      return {
        ...s,
        memoryMode: d.memory.mode,
        memoryAvailable: d.memory.available,
        qwenReady: d.qwen,
        alibaba: d.alibaba || s.alibaba,
        sessionTitle: d.stats.title || "—",
        stats: d.stats,
        messages: d.messages,
        memories: d.memories,
        supersessions: d.supersessions || [],
        graph: d.graph,
        archive: d.archive || [],
      };
    }
    case "MESSAGE":
      return { ...s, messages: [...s.messages, a.data] };
    case "MEMORY":
      return { ...s, memories: [...s.memories, a.data] };
    case "SUPERSEDE":
      return {
        ...s,
        supersessions: [a.data, ...s.supersessions],
        memories: s.memories.map((m) =>
          m.id === a.data.old_memory_id ? { ...m, superseded_by: a.data.new_memory_id } : m
        ),
      };
    case "CONTEXT":
      return { ...s, context: a.data };
    case "GRAPH":
      return { ...s, graph: a.data };
    case "STATS":
      return { ...s, stats: a.data, sessionTitle: a.data.title || s.sessionTitle };
    case "OP":
      return { ...s, ops: { ...s.ops, [a.op]: Date.now() } };
    case "ANSWER":
      return { ...s, answer: a.answer, asking: false };
    case "ASKING":
      return { ...s, asking: true, answer: "" };
    case "FORGET":
      return {
        ...s,
        messages: s.messages.map((m) =>
          m.id === a.data.message_id ? { ...m, redacted: true } : m
        ),
        memories: s.memories.map((m) =>
          m.message_id === a.data.message_id ? { ...m, redacted: true } : m
        ),
      };
    case "RESET":
      return {
        ...s,
        messages: [],
        memories: [],
        supersessions: [],
        graph: { nodes: [], edges: [] },
        context: { query: "", memories: [] },
        answer: "",
        sessionTitle: a.data.title || "—",
      };
    default:
      return s;
  }
}

/* ------------------------------------------------------------------ hook */
export function useMnemo() {
  const [state, dispatch] = useReducer(reducer, initial);
  const [toasts, setToasts] = useState([]);
  const [micOn, setMicOn] = useState(false);
  const wsRef = useRef(null);
  const recogRef = useRef(null);
  const speakerRef = useRef("You");

  const pushToast = useCallback((html, kind = "") => {
    const id = Math.random().toString(36).slice(2);
    setToasts((t) => [...t, { id, html, kind }]);
    setTimeout(() => setToasts((t) => t.filter((x) => x.id !== id)), 5200);
  }, []);
  const dismissToast = useCallback(
    (id) => setToasts((t) => t.filter((x) => x.id !== id)),
    []
  );

  /* ---- websocket ---- */
  useEffect(() => {
    let stop = false;
    const connect = () => {
      const proto = location.protocol === "https:" ? "wss" : "ws";
      const ws = new WebSocket(`${proto}://${location.host}/ws`);
      wsRef.current = ws;
      ws.onopen = () => dispatch({ type: "CONNECTED", value: true });
      ws.onclose = () => {
        dispatch({ type: "CONNECTED", value: false });
        if (!stop) setTimeout(connect, 1500);
      };
      ws.onmessage = (ev) => {
        const { type, data } = JSON.parse(ev.data);
        switch (type) {
          case "snapshot": return dispatch({ type: "SNAPSHOT", data });
          case "message": return dispatch({ type: "MESSAGE", data });
          case "memory": return dispatch({ type: "MEMORY", data });
          case "context": return dispatch({ type: "CONTEXT", data });
          case "graph": return dispatch({ type: "GRAPH", data });
          case "stats": return dispatch({ type: "STATS", data });
          case "op": return dispatch({ type: "OP", op: data.op });
          case "answer": return dispatch({ type: "ANSWER", answer: data.answer });
          case "reset": return dispatch({ type: "RESET", data });
          case "supersede":
            dispatch({ type: "SUPERSEDE", data });
            pushToast(
              `⟲ <b>Memory updated</b><br>${esc(data.subject)}: ${esc(data.reason)}`,
              "warn"
            );
            return;
          case "forget":
            dispatch({ type: "FORGET", data });
            pushToast("🙈 <b>Forgotten.</b> Removed from memory &amp; graph.");
            return;
          case "session_ended":
            pushToast(`🎓 <b>Session learned &amp; archived.</b><br>${esc(data.summary || "")}`);
            return;
          default:
            return;
        }
      };
    };
    connect();
    return () => {
      stop = true;
      wsRef.current?.close();
    };
  }, [pushToast]);

  /* ---- Web Speech API ---- */
  const micSupported =
    typeof window !== "undefined" &&
    (window.SpeechRecognition || window.webkitSpeechRecognition);

  const toggleMic = useCallback(() => {
    const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SR) return;
    if (!recogRef.current) {
      const r = new SR();
      r.continuous = true;
      r.interimResults = false;
      r.lang = "en-US";
      r.onresult = (e) => {
        const text = e.results[e.results.length - 1][0].transcript.trim();
        if (text) post("/api/message", { speaker: speakerRef.current, text });
      };
      r.onend = () => {
        if (recogRef.current?._on) r.start();
      };
      recogRef.current = r;
    }
    const r = recogRef.current;
    r._on = !r._on;
    setMicOn(r._on);
    r._on ? r.start() : r.stop();
  }, []);

  /* ---- actions ---- */
  const actions = {
    setSpeaker: (name) => (speakerRef.current = name || "You"),
    send: (speaker, text) => post("/api/message", { speaker, text }),
    ask: (question) => {
      dispatch({ type: "ASKING" });
      return post("/api/ask", { question });
    },
    forget: () => post("/api/forget"),
    endSession: () => post("/api/end-session"),
    newSession: () =>
      post("/api/new-session", { title: "Session " + new Date().toLocaleTimeString() }),
    playDemo: () => post("/api/demo/play"),
    toggleMic,
    micOn,
    micSupported: !!micSupported,
  };

  return { state, toasts, dismissToast, pushToast, actions };
}

export function esc(s) {
  return String(s).replace(/[&<>"]/g, (c) =>
    ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c])
  );
}
