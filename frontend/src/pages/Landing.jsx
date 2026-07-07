import { Link } from "react-router-dom";
import { motion } from "framer-motion";
import HeroCanvas from "../components/HeroCanvas.jsx";

const fadeUp = {
  hidden: { opacity: 0, y: 28 },
  show: { opacity: 1, y: 0, transition: { duration: 0.6, ease: [0.22, 1, 0.36, 1] } },
};
const stagger = { show: { transition: { staggerChildren: 0.09 } } };

const flowPulse = {
  hidden: { opacity: 0, y: 28 },
  show: (i) => ({
    opacity: 1,
    y: 0,
    transition: { duration: 0.6, ease: [0.22, 1, 0.36, 1], delay: i * 0.08 },
  }),
  pulse: {
    boxShadow: [
      "0 0 0 0 rgba(124, 92, 255, 0.3)",
      "0 0 30px 8px rgba(124, 92, 255, 0.1)",
      "0 0 0 0 rgba(124, 92, 255, 0)",
    ],
    transition: { duration: 2.5, repeat: Infinity, delay: 0 },
  },
};

const OPS = [
  { k: "remember", c: "#7c5cff", d: "Every message is distilled into durable memories — preferences, constraints, goals — and stored in a hybrid graph + vector store via Cognee." },
  { k: "recall", c: "#22d3ee", d: "Before answering, the agent ranks all it knows and loads only the most critical memories that fit its limited context window." },
  { k: "improve", c: "#34d399", d: "Memory persists across sessions. The more you talk to Mnemo, the more accurate its decisions become — continual learning, not a reset every time." },
  { k: "forget", c: "#fb7185", d: "When a preference changes, the outdated memory is superseded. Say “off the record” and it’s pruned from memory entirely." },
];

const FEATURES = [
  { icon: "🧠", t: "Persistent memory", d: "Preferences, constraints and goals survive across every session — no more repeating yourself." },
  { icon: "⟲", t: "Timely forgetting", d: "Went from vegetarian to pescatarian? Mnemo supersedes the stale memory the moment it hears the change." },
  { icon: "⊹", t: "Context-budgeted recall", d: "Ranks memories by relevance × importance × recency and loads only the top few — critical recall in a limited window." },
  { icon: "🎯", t: "Better decisions", d: "“What should I grab for lunch?” pulls your diet, allergies and taste — and gets sharper as it learns." },
  { icon: "🌐", t: "3D memory graph", d: "Watch a living force-directed graph of you, your topics and your memories — orbit it in 3D." },
  { icon: "☁️", t: "Qwen on Alibaba Cloud", d: "Reasoning runs on Qwen via Alibaba Cloud Model Studio; memory on open-source Cognee." },
];

const STEPS = [
  { n: "01", t: "Tell", d: "You chat with the agent — type or speak." },
  { n: "02", t: "Remember", d: "Qwen extracts durable memories; Cognee stores them." },
  { n: "03", t: "Update", d: "Outdated memories are superseded and forgotten." },
  { n: "04", t: "Recall", d: "The critical few memories are loaded into context." },
  { n: "05", t: "Decide", d: "Mnemo replies — personalized, and better each time." },
];

export default function Landing() {
  return (
    <div className="landing">
      <div className="landing-aurora" />

      {/* nav */}
      <nav className="l-nav">
        <div className="l-brand">
          <span className="l-logo">◉</span> Mnemo
        </div>
        <div className="l-nav-links">
          <a href="#how">How it works</a>
          <a href="#ops">Operations</a>
          <a href="#features">Features</a>
          <Link to="/studio" className="l-cta-sm">Open the agent →</Link>
        </div>
      </nav>

      {/* hero */}
      <header className="l-hero">
        <div className="l-hero-canvas">
          <HeroCanvas />
        </div>
        <motion.div className="l-hero-copy" variants={stagger} initial="hidden" animate="show">
          <motion.div variants={fadeUp} className="l-pill">
            ☁️ QwenCloud Hackathon · Track 1 — MemoryAgent
          </motion.div>
          <motion.h1 variants={fadeUp} className="l-title">
            An agent that <span className="grad">remembers you</span> — and gets smarter every session.
          </motion.h1>
          <motion.p variants={fadeUp} className="l-sub">
            Mnemo is a personal <b>memory agent</b>. It learns your preferences, forgets what goes
            out of date, and recalls just the <b>critical memories</b> it needs to make better
            decisions — powered by <b>Qwen on Alibaba Cloud</b> and <b>Cognee</b> memory.
          </motion.p>
          <motion.div variants={fadeUp} className="l-hero-actions">
            <Link to="/studio" className="l-cta">Open the agent</Link>
            <a className="l-ghost" href="#how">See how it works</a>
          </motion.div>
          <motion.div variants={fadeUp} className="l-stack">
            <span>Qwen</span><i>·</i><span>Alibaba Cloud</span><i>·</i><span>Cognee</span>
            <i>·</i><span>FastAPI</span><i>·</i><span>React Three Fiber</span>
          </motion.div>
        </motion.div>
      </header>

      {/* problem */}
      <Section>
        <div className="l-problem">
          <motion.h2 variants={fadeUp} className="l-h2">
            Most assistants have <span className="grad-bad">amnesia between every session</span>.
          </motion.h2>
          <motion.p variants={fadeUp} className="l-p">
            You tell them you’re allergic to peanuts on Monday; by Friday they’ve forgotten. They
            hoard everything and recall nothing useful, and they never notice when your preferences
            change. Mnemo is the memory layer that accumulates experience, forgets what’s outdated,
            and recalls the right thing at the right moment.
          </motion.p>
        </div>
      </Section>

      {/* how it works */}
      <Section id="how">
        <motion.h2 variants={fadeUp} className="l-h2 center">The agent loop</motion.h2>
        <motion.p variants={fadeUp} className="l-p center">
          Five steps, every turn — remember, update, recall within budget, decide.
        </motion.p>
        <div className="l-steps-container">
          <svg className="l-steps-arrows" viewBox="0 0 1200 200" preserveAspectRatio="none">
            <defs>
              <marker id="arrowhead" markerWidth="10" markerHeight="10" refX="9" refY="3" orient="auto">
                <polygon points="0 0, 10 3, 0 6" fill="#7c5cff" />
              </marker>
            </defs>
            {[0, 1, 2, 3].map((i) => (
              <motion.line
                key={`arrow-${i}`}
                x1={`${(i + 1) * 20}%`} y1="50%" x2={`${(i + 1) * 20 + 14}%`} y2="50%"
                stroke="#7c5cff" strokeWidth="2" markerEnd="url(#arrowhead)" opacity="0.4"
                initial={{ pathLength: 0, opacity: 0 }}
                whileInView={{ pathLength: 1, opacity: 0.6 }}
                transition={{ duration: 0.8, delay: i * 0.15, repeat: Infinity, repeatDelay: 2.5 }}
              />
            ))}
          </svg>
          <motion.div className="l-steps" variants={stagger} initial="hidden" whileInView="show" viewport={{ once: false, amount: 0.3 }}>
            {STEPS.map((s, i) => (
              <motion.div key={s.n} variants={flowPulse} custom={i} className="l-step glass" animate={i === 0 ? "pulse" : ""}>
                <div className="l-step-n">{s.n}</div>
                <div className="l-step-t">{s.t}</div>
                <div className="l-step-d">{s.d}</div>
                <motion.div
                  className="l-step-pulse-ring"
                  animate={{ scale: [1, 1.15, 1], opacity: [1, 0.3, 0] }}
                  transition={{ duration: 2.5, repeat: Infinity }}
                />
              </motion.div>
            ))}
          </motion.div>
        </div>
      </Section>

      {/* operations */}
      <Section id="ops">
        <motion.h2 variants={fadeUp} className="l-h2 center">Cognee’s four operations, as agent mechanics</motion.h2>
        <motion.div variants={stagger} className="l-ops">
          {OPS.map((o) => (
            <motion.div key={o.k} variants={fadeUp} className="l-op glass" style={{ "--oc": o.c }}>
              <div className="l-op-dot" />
              <div className="l-op-k">{o.k}()</div>
              <div className="l-op-d">{o.d}</div>
            </motion.div>
          ))}
        </motion.div>
      </Section>

      {/* features */}
      <Section id="features">
        <motion.h2 variants={fadeUp} className="l-h2 center">Built for the MemoryAgent track</motion.h2>
        <motion.div variants={stagger} className="l-features">
          {FEATURES.map((f) => (
            <motion.div key={f.t} variants={fadeUp} className="l-feat glass">
              <div className="l-feat-ic">{f.icon}</div>
              <div className="l-feat-t">{f.t}</div>
              <div className="l-feat-d">{f.d}</div>
            </motion.div>
          ))}
        </motion.div>
      </Section>

      {/* final cta */}
      <Section>
        <motion.div variants={fadeUp} className="l-final glass">
          <h2 className="l-h2">Give your agent a memory.</h2>
          <p className="l-p">Open the studio and watch Mnemo learn you, live and in 3D.</p>
          <Link to="/studio" className="l-cta">Open the agent →</Link>
        </motion.div>
      </Section>

      <footer className="l-footer">
        <span>◉ Mnemo</span>
        <span>QwenCloud Hackathon · Track 1 MemoryAgent · Qwen on Alibaba Cloud + Cognee</span>
      </footer>
    </div>
  );
}

function Section({ children, id }) {
  return (
    <motion.section
      id={id}
      className="l-section"
      variants={stagger}
      initial="hidden"
      whileInView="show"
      viewport={{ once: true, amount: 0.2 }}
    >
      {children}
    </motion.section>
  );
}
