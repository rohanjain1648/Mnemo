# Mnemo — Architecture

Mnemo is a **personal memory agent**. You chat with it; it remembers durable
facts about you, forgets what goes out of date, recalls only the *critical*
memories that fit a limited context window, and replies with **Qwen on Alibaba
Cloud**. Long-term memory is an open-source **Cognee** hybrid graph + vector
store.

## System diagram

```mermaid
flowchart TB
  subgraph Browser["Browser — React + Vite SPA"]
    L["Landing page /<br/>(framer-motion)"]
    S["Studio /studio<br/>Conversation · Memory profile · 3D graph · Context panel"]
    H["useMnemo() hook<br/>WebSocket + REST"]
    S --- H
  end

  subgraph Server["Alibaba Cloud ECS / compute — FastAPI (Python, async)"]
    API["main.py<br/>REST /api/* + WebSocket /ws"]
    AG["pipeline.py — MemoryAgent<br/>chat() · select_context() · forget() · improve()"]
    QL["qwen_llm.py<br/>extract · supersede · reply · answer"]
    AC["alibaba_cloud.py<br/>DashScope client factory (PROOF FILE)"]
    MEM["memory.py — CogneeMemory<br/>remember · recall · improve · forget"]
    WS["ws_manager.py<br/>broadcast to all tabs"]
    API --> AG --> QL --> AC
    AG --> MEM
    AG --> WS
    API --> WS
  end

  subgraph Alibaba["Alibaba Cloud"]
    QWEN["Model Studio / DashScope<br/>qwen-plus · qwen-turbo<br/>(OpenAI-compatible endpoint)"]
  end

  subgraph Store["Cognee memory (local by default)"]
    G["Graph store (SQLite / Kuzu)"]
    V["Vector store (LanceDB)<br/>local fastembed embeddings"]
  end

  H <-- "REST: /api/message /api/ask /api/forget<br/>WS: message · memory · supersede · context · graph" --> API
  AC -- "HTTPS (Qwen inference)" --> QWEN
  MEM -- "add / search / cognify / prune" --> G
  MEM --> V
```

## The agent loop (one turn)

For every user message, `MemoryAgent.chat()` runs:

```
message ─▶ 1. remember()        Cognee.add + Qwen extract_memories → new Memory[]
        ─▶ 2. supersede check    for each new memory with a prior on the same
                                  subject → Qwen judge_supersession → mark the
                                  old memory superseded (timely forgetting)
        ─▶ 3. select_context()    rank ALL active memories by
                                  relevance × importance × recency, keep top-K
                                  (context_budget) → "critical memories in a
                                  limited window"
        ─▶ 4. agent_reply()       Qwen answers, grounded ONLY in the recalled
                                  memories + recent turns
        ─▶ 5. broadcast           message · memory · supersede · context · graph
                                  · stats stream to every open tab over WebSocket
```

Cross-session: the Cognee store persists between sessions, so the agent keeps
accumulating experience and its decisions get more accurate the more it learns.

## How the track's criteria map to the code

| MemoryAgent criterion | Where it lives |
|---|---|
| Efficient memory **storage & retrieval** | `memory.py` (Cognee hybrid graph + vector: `remember`/`recall`) |
| **Timely forgetting** of outdated info | `pipeline.py` supersession + `qwen_llm.judge_supersession` → `Memory.superseded_by` |
| **Recalling critical memories within a limited context window** | `pipeline.py` `select_context()` — ranks by relevance × importance × recency, caps at `CONTEXT_BUDGET` |
| Autonomously **accumulates experience** / cross-session | Cognee persistence + `end_session_learn()` (`cognify` / continual learning) |
| **Increasingly accurate decisions** | `agent_reply()` grounded in recalled memory; more memory ⇒ better recommendations |

## Alibaba Cloud integration

Every **agent-facing** LLM token flows through Alibaba Cloud Model Studio
(DashScope) — extraction, supersession judgment, replies, and Q&A all go
through the single client built in
**[`backend/app/alibaba_cloud.py`](backend/app/alibaba_cloud.py)** from
`DASHSCOPE_API_KEY` / `DASHSCOPE_BASE_URL`.

Cognee's *internal* background graph-enrichment (`cognify`) has a
configurable provider (`LLM_*` in `.env`): Qwen on DashScope by default, or
offloaded to Groq's OpenAI-compatible endpoint so cognify's bursts of calls
don't consume the DashScope quota the live agent loop depends on. See
[ALIBABA_CLOUD.md](ALIBABA_CLOUD.md) for the deployment-proof details.

## Graceful degradation

- **No `DASHSCOPE_API_KEY`** → `qwen_llm.py` uses deterministic heuristics
  (regex memory extraction, numeric/keyword supersession) so the demo runs
  fully offline.
- **No Cognee installed** → `CogneeMemory.available = False`; the agent runs on
  its in-memory ledger and reports `memory: degraded`.

The agent loop, supersession, and context-budgeted recall work in every mode.
