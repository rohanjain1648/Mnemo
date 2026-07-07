# Mnemo — the agent that remembers you

> **QwenCloud Hackathon · Track 1: MemoryAgent**
> A personal memory agent that accumulates experience, remembers your
> preferences, forgets what goes out of date, and recalls just the critical
> memories it needs to make better decisions — powered by **Qwen on Alibaba
> Cloud** and **Cognee**.

Most assistants have amnesia between sessions. You tell them you're allergic to
peanuts on Monday; by Friday it's gone. Worse — they never notice when your
preferences *change*, so a naive memory system just stacks a second,
contradictory fact on top of the first and hopes for the best. Mnemo is the
missing memory layer: you chat with it, it distills durable memories about
you, supersedes the ones that become outdated, and — crucially — recalls only
the **most critical memories that fit a limited context window** before it
answers.

```
You:    A couple of things to remember: I'm vegetarian, and I'm allergic to peanuts.
Mnemo:  Got it — vegetarian and a peanut allergy, noted. I'll keep both in mind.
You:    Actually, update that — I've started eating fish, so I'm pescatarian now.
        ⟲ superseded  diet: "vegetarian" → "pescatarian"   (forgotten as outdated)
You:    What should I grab for lunch near the office?
        ⊹ recalled into context: [constraint/diet] [constraint/peanut] [preference/coffee]
Mnemo:  Since you're pescatarian and avoid peanuts, a salmon poke bowl (hold the
        peanut topping) would hit the spot — want a dark-roast coffee to go with it?
```

That whole exchange — remember, forget-the-outdated, recall-the-critical-few,
decide — is the product.

---

## Table of contents

1. [Track fit at a glance](#track-fit-at-a-glance)
2. [The agent loop](#the-agent-loop)
3. [Architecture](#architecture)
4. [Deep dive: context-budgeted recall](#deep-dive-context-budgeted-recall)
5. [Deep dive: timely forgetting](#deep-dive-timely-forgetting)
6. [Data model](#data-model)
7. [Qwen on Alibaba Cloud](#qwen-on-alibaba-cloud)
8. [Cognee: the memory store](#cognee-the-memory-store)
9. [REST + WebSocket API](#rest--websocket-api)
10. [Frontend](#frontend)
11. [Graceful degradation](#graceful-degradation)
12. [Configuration reference](#configuration-reference)
13. [Getting started](#getting-started)
14. [Project layout](#project-layout)
15. [Deployment](#deployment)
16. [Known limitations & roadmap](#known-limitations--roadmap)
17. [FAQ](#faq)
18. [License](#license)

---

## Track fit at a glance

| Track 1 asks for… | Mnemo does it in… |
|---|---|
| Efficient memory **storage & retrieval** | Cognee hybrid graph + vector store ([memory.py](backend/app/memory.py)) |
| **Timely forgetting** of outdated information | supersession engine ([pipeline.py](backend/app/pipeline.py) + `qwen_llm.judge_supersession`) |
| **Recalling critical memories within limited context windows** | `select_context()` — ranks by relevance × importance × recency, caps at a budget |
| Autonomously **accumulates experience**, cross-session | Cognee persistence + `improve()`/`cognify` on session end |
| **Increasingly accurate decisions** | agent replies grounded in recalled memory; more memory ⇒ sharper answers |

Full diagrams and criteria mapping: **[ARCHITECTURE.md](ARCHITECTURE.md)**.
Proof of Alibaba Cloud: **[ALIBABA_CLOUD.md](ALIBABA_CLOUD.md)**.

---

## The agent loop

For every message, `MemoryAgent.chat()` ([pipeline.py](backend/app/pipeline.py))
runs five steps:

1. **remember** — the raw message is stored in Cognee (`cognee.add`,
   timestamped); Qwen (`qwen-turbo`) extracts 0–3 durable memories from it,
   each typed (preference / constraint / goal / fact / decision / event /
   profile), subject-keyed (e.g. `diet`, `coffee`, `travel`), and scored for
   **importance** (0–1).
2. **supersede** — each new memory is checked against prior *active* memories
   on the same subject. Qwen (`qwen-plus`) judges whether the new one makes an
   old one *outdated* — a changed preference, a lifted constraint, a reversed
   decision — as opposed to merely adding detail. A genuine replacement marks
   the old memory `superseded_by` the new one, dropping it out of all future
   recall. This is the track's **timely forgetting**.
3. **recall (budgeted)** — `select_context()` scores **every** active memory
   and keeps only the top `CONTEXT_BUDGET` (default 6). The agent never dumps
   its whole memory store into the prompt — it recalls the *critical few*
   that fit the window. The recalled set is broadcast to the UI so you can
   see exactly what the agent loaded, per turn.
4. **reply** — Qwen (`qwen-plus`) answers, grounded only in those recalled
   memories plus the last few conversational turns.
5. **broadcast** — every step streams to the browser over one WebSocket:
   the message, each new memory, any supersession, the recalled context, the
   rebuilt memory graph, and updated stats. The UI never polls.

Across sessions the Cognee store persists, so the agent keeps getting to know
you and its recommendations improve. Ending a session (`improve()`) runs
`cognify` to enrich the graph, generates a summary, and archives the session.

---

## Architecture

```
┌────────────────────────── Browser ──────────────────────────┐
│  Landing (/)                    Studio (/studio)            │
│  framer-motion explainer        ┌──────────┬─────────┬─────┐│
│                                 │ Conversa-│ Memory  │ 3D  ││
│                                 │ tion +   │ profile │graph││
│                                 │ Composer │ +superse│+ctx ││
│                                 └──────────┴─────────┴─────┘│
│              useMnemo() — one WebSocket + REST POSTs        │
└──────────────────┬─────────────────────────┬────────────────┘
                   │ REST                    │ WS event stream
                   ▼                         ▲
┌───────────────── FastAPI ──────────────────┴────────────────┐
│  main.py — routes + WSManager (broadcast to every tab)      │
│                                                              │
│  MemoryAgent (pipeline.py)                                  │
│    chat()      remember → supersede → recall → reply → cast │
│    ask()       budgeted recall + Cognee search → answer     │
│    forget_last_offrecord()   redact + prune + re-broadcast  │
│    end_session_learn()       improve → summarize → archive  │
│         │                            │                       │
│         ▼                            ▼                       │
│  qwen_llm.py                  memory.py (CogneeMemory)      │
│  • extract_memories()  turbo  • remember() / recall()       │
│  • judge_supersession() plus  • improve() / forget()        │
│  • agent_reply()        plus  • degrades gracefully when    │
│  • answer_question()    plus    Cognee is unavailable       │
│  • heuristic fallbacks        │                              │
│         │                     │                              │
│         ▼                     ▼                              │
│  alibaba_cloud.py      Cognee (hybrid graph + vector,       │
│  DashScope client      local SQLite + LanceDB by default;   │
│  factory (PROOF FILE)  internal cognify LLM configurable)   │
└──────────────────────────────────────────────────────────────┘
                   │
                   ▼
     Alibaba Cloud Model Studio (DashScope)
     qwen-plus (reasoning) · qwen-turbo (fast extraction)
```

Two properties worth highlighting:

- **The hot path never waits on the memory layer.** `cognee.add` is cheap;
  the expensive graph build (`cognify`) is batched in the background every
  `COGNIFY_EVERY` messages (default 4) via `asyncio.create_task`.
- **The supersession judge is opportunistic.** It only runs when a new memory
  shares a subject with an existing active one — no wasted reasoning calls.

---

## Deep dive: context-budgeted recall

This is the core of the track's *"recalling critical memories within limited
context windows"* requirement, and it's a deliberate algorithm, not
search-and-hope. From [pipeline.py](backend/app/pipeline.py):

```python
def score(m: Memory) -> float:
    relevance = token_overlap(query, m) + (1.5 if m.subject in query_tokens else 0)
    recency   = 1.0 - 0.5 * ((now_t - m.t_index) / now_t)   # 1.0 newest → ~0.5 oldest
    durable   = 0.3 if m.type in DURABLE_TYPES else 0.0     # preference/constraint/goal/profile
    return (relevance + 1.0) * (0.5 + m.importance) * recency + durable

return sorted(active_memories, key=score, reverse=True)[:CONTEXT_BUDGET]
```

Three signals, multiplied so they gate each other:

- **Relevance** — token overlap between the query and the memory's statement,
  subject, and value, with a bonus when the memory's canonical subject appears
  verbatim in the query.
- **Importance** — assigned at extraction time. Constraints (allergies!) and
  profile facts default high (0.9); passing events default low (0.4). A
  high-importance memory can win with modest relevance; an unimportant one
  can't ride on relevance alone.
- **Recency** — newer memories outrank older ones on ties, decaying to ~0.5×,
  never to zero — old constraints still matter.

Durable memory types get a small additive bump so a preference is never
crowded out entirely by chatty recent facts. Only the top `CONTEXT_BUDGET`
(default **6**) enter the prompt; the UI's context panel shows exactly which
ones, every turn. Superseded and redacted memories are excluded *before*
scoring — a stale memory can never win the ranking, because it's no longer in
the race.

---

## Deep dive: timely forgetting

Two mechanisms, deliberately distinct:

**1. Supersession (automatic).** When a new memory shares a subject with an
active older one, `judge_supersession()` asks Qwen whether it's a genuine
*replacement* — not just additional detail:

```
You maintain a personal assistant's long-term memory. Decide whether a NEW
memory makes any PRIOR memory about the same subject OUTDATED (a changed
preference, a lifted or altered constraint, an updated fact, a reversed
decision). Only flag genuine replacements, not additional detail.
```

A replacement sets `old.superseded_by = new.id`. The old memory isn't
deleted — it's visible in the UI's "Superseded — forgotten as outdated" panel
(struck through, with the reason and confidence) and as a dashed **⟲
replaces** edge in the 3D graph, but it is excluded from recall forever.
Transparent forgetting, not silent deletion.

**2. Off the record (explicit).** Phrases like *"off the record"*, *"don't
store this"*, or *"forget this"* mark the message and all memories extracted
from it as redacted, and call `cognee.prune` so it leaves durable memory too.
That one is a hard delete.

---

## Data model

Defined in [models.py](backend/app/models.py) (Pydantic v2, validated at
every API boundary):

```python
class Memory(BaseModel):
    type: Literal["preference","constraint","goal","fact",
                  "decision","event","profile"]
    subject: str              # canonical topic: "diet", "coffee", "travel"…
    statement: str            # normalized third-person restatement
    value: Optional[str]      # the key term: "pescatarian", "dark roast"…
    importance: float         # 0..1 — how critical to remember long-term
    superseded_by: Optional[str]  # id of the memory that replaced this one
    redacted: bool            # explicitly forgotten

    @property
    def active(self) -> bool:
        return not self.redacted and self.superseded_by is None
```

Default importance by type (overridable by the extractor per-memory):

| type | default importance | durable? |
|---|---|---|
| constraint | 0.90 | ✓ |
| profile | 0.90 | ✓ |
| preference | 0.80 | ✓ |
| goal | 0.75 | ✓ |
| decision | 0.70 | — |
| fact | 0.50 | — |
| event | 0.40 | — |

`Message` (a conversation turn, user or agent — agent turns record which
memory ids were in context via `context_ids`) and `Supersession` (old id, new
id, reason, confidence) complete the model.

---

## Qwen on Alibaba Cloud

All **agent-facing** reasoning runs on **Qwen** via **Alibaba Cloud Model
Studio (DashScope)**, through its OpenAI-compatible endpoint. The single
integration point is [`backend/app/alibaba_cloud.py`](backend/app/alibaba_cloud.py)
— the hackathon's "proof file"; every LLM call in
[`qwen_llm.py`](backend/app/qwen_llm.py) goes through the one client it builds.

| Model | Job | Why |
|---|---|---|
| `qwen-turbo` | per-message memory extraction | fast, runs on every turn |
| `qwen-plus` | supersession judgment, agent replies, Q&A | stronger reasoning, runs when needed |

`GET /healthz` echoes the live Alibaba Cloud config (provider, region, base
URL, both models) so a judge can confirm at runtime that inference is hitting
Alibaba Cloud:

```json
{ "ok": true, "qwen": true,
  "alibaba_cloud": {
    "provider": "Alibaba Cloud Model Studio (DashScope)",
    "region": "ap-southeast-1",
    "base_url": "https://dashscope-intl.aliyuncs.com/compatible-mode/v1",
    "reasoning_model": "qwen-plus", "fast_model": "qwen-turbo",
    "configured": true } }
```

---

## Cognee: the memory store

Cognee provides the durable layer — a hybrid graph + vector store, local by
default (SQLite + LanceDB, `fastembed` embeddings — nothing external to
provision):

| Op | Cognee call | In Mnemo |
|---|---|---|
| remember | `cognee.add(dataset="mnemo")` | every message, cheap + non-blocking |
| recall | `cognee.search(GRAPH_COMPLETION \| TEMPORAL \| …)` | feeds retrieved context into Q&A |
| improve | `cognee.cognify(…)` | batched every 4 messages + at session end |
| forget | `cognee.prune.prune_data()` | "off the record" hard delete |

**Cognee's internal LLM is configurable** (the `LLM_*` vars in `.env`).
`cognify` fires bursts of its own LLM calls for entity/relationship
extraction, so you can either keep it on Qwen via DashScope (default in
`.env.example` — everything on Alibaba Cloud), or offload it to **Groq**'s
OpenAI-compatible endpoint to preserve DashScope quota for the live agent
loop. Either way, the agent's own reasoning — everything a user ever sees —
runs on Qwen, unconditionally. Details: [ALIBABA_CLOUD.md](ALIBABA_CLOUD.md).

---

## REST + WebSocket API

All routes in [main.py](backend/app/main.py):

| Method | Path | Body | Does |
|---|---|---|---|
| `POST` | `/api/message` | `{speaker, text}` | The full agent loop: remember → supersede → recall → reply |
| `POST` | `/api/ask` | `{question}` | Q&A over memory (budgeted recall + Cognee search) |
| `POST` | `/api/forget` | — | Redacts the most recent "off the record" message + its memories |
| `POST` | `/api/end-session` | — | `improve()` + summary + archive (continual learning) |
| `POST` | `/api/new-session` | `{title}` | Fresh session (durable Cognee memory persists underneath) |
| `POST` | `/api/demo/play` | — | Plays the scripted 8-turn onboarding demo |
| `GET` | `/api/state` | — | Full snapshot: stats, memory/Qwen status, messages, memories, supersessions, graph, archive |
| `GET` | `/healthz` | — | Liveness + live Alibaba Cloud config |
| `WS` | `/ws` | — | On connect: one `snapshot`; then a live stream (below) |

WebSocket events the UI reacts to (no polling anywhere):

| Event | Payload | Fires when |
|---|---|---|
| `message` | Message | any turn, user or agent |
| `memory` | Memory | a new memory is extracted |
| `supersede` | Supersession | an old memory is retired as outdated |
| `context` | `{query, memories[]}` | recall selects the working context for a turn |
| `graph` | `{nodes, edges}` | the memory graph is rebuilt |
| `stats` / `op` / `answer` / `forget` / `session_ended` / `reset` | — | bookkeeping, op-pill flashes, Q&A, redaction, archive, new session |

---

## Frontend

Vite + React 18, two routes:

- **`/` — Landing.** Framer-motion explainer: the pitch, the five-step agent
  loop, the four operations as agent mechanics.
- **`/studio` — Studio.** Three columns:
  - **Conversation** — chat with the agent (type, or browser mic via the Web
    Speech API — no STT key), plus ▶ Play demo.
  - **Memory profile** — everything Mnemo currently believes about you,
    sorted by importance with per-type icons/colors, plus the "Superseded —
    forgotten as outdated" panel showing every retirement with its reason.
  - **3D memory graph + context panel** — a live force-directed graph
    (`d3-force-3d` layout, React Three Fiber render): you at the center,
    subjects, and memories colored by type; superseded memories connected by
    dashed **⟲ replaces** edges. Below it, the context panel shows exactly
    which memories were recalled for the last reply.

Four **operation pills** (remember / recall / improve / forget) in the top
bar light up only when the corresponding backend call actually fires.

---

## Graceful degradation

Every layer has a floor it can't fall through:

| Missing | What happens |
|---|---|
| `DASHSCOPE_API_KEY` | Extraction/supersession/replies fall back to deterministic heuristics (regex memory extraction incl. a spoken-number parser, numeric + change-phrase supersession, keyword answers). Status chip: `qwen: heuristic`. |
| Cognee not installed | `CogneeMemory.available=False`; every method a safe no-op; the agent runs on its in-memory ledger. Status chip: `memory: degraded`. |
| Malformed JSON from Qwen | `_chat_json` regex-rescues a `{...}` block before giving up. |

The agent loop, supersession, and context-budgeted recall work in **every**
mode — verified end-to-end in pure heuristic mode with zero keys. Set
`USE_COGNEE=false` to skip the heavy Cognee install while iterating.

---

## Configuration reference

From [.env.example](backend/.env.example) — read via `pydantic-settings`
*and* loaded into `os.environ` (Cognee reads the `LLM_*`/`EMBEDDING_*` vars
directly from the environment):

| Variable | Default | Purpose |
|---|---|---|
| `DASHSCOPE_API_KEY` | — | Alibaba Cloud Model Studio key ([get one](https://www.alibabacloud.com/help/en/model-studio/get-api-key)) |
| `DASHSCOPE_BASE_URL` | intl (Singapore) endpoint | Use the Beijing endpoint for mainland keys |
| `QWEN_MODEL` | `qwen-plus` | reasoning: replies, supersession, Q&A |
| `QWEN_FAST_MODEL` | `qwen-turbo` | fast per-message extraction |
| `USE_COGNEE` | `true` | disable to skip the heavy install |
| `COGNEE_DATASET` | `mnemo` | Cognee dataset name |
| `COGNIFY_EVERY` | `4` | background graph build every N messages |
| `CONTEXT_BUDGET` | `6` | max memories recalled into context per turn |
| `LLM_PROVIDER/MODEL/API_KEY/ENDPOINT` | Qwen via DashScope | Cognee's *internal* cognify LLM — or point at Groq (see `.env.example`) |
| `EMBEDDING_PROVIDER/MODEL/DIMENSIONS` | fastembed / MiniLM-L6 / 384 | local embeddings, no cloud key |
| `HOST` / `PORT` | `0.0.0.0` / `8000` | server bind |

---

## Getting started

### Prerequisites
- Python 3.10+ (developed on 3.12), Node.js 18+
- An Alibaba Cloud Model Studio API key (optional — heuristic mode without it)

### Run it

```bash
# 1. Frontend (Vite + React + R3F)
cd mnemo/frontend
npm install
npm run build            # emits frontend/dist, which the backend serves

# 2. Backend (FastAPI)
cd ../backend
python -m venv .venv
.venv\Scripts\activate            # Windows
# source .venv/bin/activate       # macOS/Linux
pip install -r requirements.txt
copy .env.example .env            # then add DASHSCOPE_API_KEY
python run.py                     # → http://localhost:8000
```

Open **http://localhost:8000** → **Open the agent** → **▶ Play demo**, and
watch it learn "Alex" — including the vegetarian→pescatarian supersession and
a context-grounded lunch recommendation.

Frontend hot-reload for development: `npm run dev` (proxies `/api` + `/ws`
to `:8000` — keep `python run.py` running too).

---

## Project layout

```
mnemo/
  backend/
    run.py                    single entrypoint
    requirements.txt          openai (→ DashScope), cognee, fastapi …
    .env.example
    app/
      main.py                 FastAPI: REST + WebSocket + serves the SPA
      pipeline.py             MemoryAgent — the agent loop + select_context()
      qwen_llm.py             Qwen calls: extract / supersede / reply / answer (+ heuristics)
      alibaba_cloud.py        Alibaba Cloud DashScope client factory  ← proof file
      memory.py               Cognee wrapper: remember / recall / improve / forget
      models.py               Message / Memory / Supersession (Pydantic)
      ws_manager.py           WebSocket broadcast
      demo_script.py          scripted 8-turn onboarding demo
  frontend/                   Vite + React + React Three Fiber
    src/
      lib/useMnemo.js         WebSocket + REST + Web Speech state hook
      components/             Graph3D, HeroCanvas, StudioPanels
      pages/                  Landing, Studio
  ARCHITECTURE.md             diagrams + criteria mapping
  ALIBABA_CLOUD.md            proof of Alibaba Cloud + ECS deployment guide
  Dockerfile                  single-image build (frontend + backend)
  LICENSE                     MIT
```

---

## Deployment

```bash
docker build -t mnemo .
docker run -p 8000:8000 --env-file backend/.env mnemo
```

One image serves the API, the WebSocket, and the built UI from a single
origin. For the hackathon, deploy to an **Alibaba Cloud ECS** instance —
**[ALIBABA_CLOUD.md](ALIBABA_CLOUD.md)** has the step-by-step guide plus
exactly what to show in the deployment-proof recording (console → terminal →
`/healthz` → live browser reply).

---

## Known limitations & roadmap

Being direct about what's built versus aspirational:

- **Live session state is in-process.** The transcript, memory ledger, and
  archive live in `MemoryAgent` — a restart clears the live session (durable
  Cognee memory survives). No multi-worker story yet.
- **Single user.** One memory profile per deployment; multi-tenant isolation
  (per-user datasets + auth) is the first production step.
- **Relevance is lexical.** `select_context()` scores by token overlap;
  swapping in embedding similarity (the vectors already exist in Cognee) is a
  natural upgrade that doesn't change the architecture.
- **No export button yet.** Everything is already in `GET /api/state`; a UI
  for it is a small follow-up.

None of this blocks the core loop — remember, supersede, budgeted recall,
and reply are fully wired and verified end-to-end, including in heuristic
mode with zero keys.

---

## FAQ

**Does it work without a DashScope key or Cognee installed?**
Yes, both independently — deterministic heuristics and an in-memory ledger
keep the full loop running, and the status chips say so honestly.

**How is "forgetting" different from deleting?**
Supersession retires a memory transparently (visible, struck-through, with a
reason) while removing it from all recall. "Off the record" is the hard
delete — redacted from the ledger *and* pruned from Cognee.

**Why cap recall at 6 memories instead of using a huge context?**
Because the track asks for exactly that discipline — and because ranked,
budgeted recall keeps answers grounded in what *matters* rather than diluted
by everything ever said. The budget is one env var (`CONTEXT_BUDGET`) if you
want to experiment.

**What exactly runs on Alibaba Cloud?**
Every agent-facing LLM call (extraction, supersession, replies, Q&A) —
through the one client in `alibaba_cloud.py`. The backend itself deploys to
Alibaba Cloud ECS. Cognee's internal cognify LLM is configurable (Qwen by
default, Groq offload optional) — see [ALIBABA_CLOUD.md](ALIBABA_CLOUD.md).

---

## License

MIT — see [LICENSE](LICENSE).
