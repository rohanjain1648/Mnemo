# Mnemo — Demo Video Script

Two separate recordings, per the QwenCloud hackathon rules:

1. **Main demo video** (~5:30–6:30) — "a video that demonstrates your submission
   functioning." Script below.
2. **Alibaba Cloud proof clip** (~45–60s, separate upload) — do NOT merge this
   into video 1; the rules ask for it as its own recording. Script at the bottom.

Timings assume you actually click through the app rather than describe it —
adjust in editing. Lines marked **VO** are voiceover / on-camera narration to
read; **ON SCREEN** is what should be visible while you say it.

---

## Pre-recording checklist

- [ ] `DASHSCOPE_API_KEY` set in `backend/.env` so chips show `qwen: live` (not `heuristic`) — the demo works either way, but "live" looks better on camera.
- [ ] `cd frontend && npm run build`, then `cd ../backend && python run.py`
- [ ] Open `http://localhost:8000` fresh (or your Alibaba Cloud ECS public URL) in a clean browser window, no other tabs/toasts stacked up
- [ ] Have `ARCHITECTURE.md`'s diagram open in a second tab (render it on GitHub, or in a Mermaid live editor) for the architecture beat
- [ ] Screen resolution ≥ 1440×900 so the three Studio columns aren't cramped

---

## 0:00 – 0:25 — Cold open (the problem)

**ON SCREEN:** Black/blank, or a plain slide with the words "Every AI assistant forgets you the moment the session ends."

**VO:**
> "You tell an assistant you're allergic to peanuts on Monday. By Friday, it's forgotten. It hoards every word you've ever said, but can't tell you which three things actually matter right now. And when your preferences change, it never notices — it just keeps confidently repeating the old, wrong thing.
>
> That's the MemoryAgent problem. This is Mnemo — my submission for Track 1."

---

## 0:25 – 1:00 — What Mnemo is (30s pitch)

**ON SCREEN:** Cut to the Mnemo landing page (`/`), slow scroll from hero to the "agent loop" section.

**VO:**
> "Mnemo is a personal memory agent. You talk to it like a chat assistant, but every message runs through four operations: it *remembers* durable facts about you, *forgets* the ones that go out of date, *recalls* only the handful of memories that actually matter for what you just asked, and uses that to make a better decision than it could last time.
>
> Reasoning runs on **Qwen**, served by **Alibaba Cloud Model Studio**. Long-term memory is **Cognee** — an open-source hybrid graph and vector store."

**ON SCREEN:** Pause on the "Cognee's four operations, as agent mechanics" section (`remember` / `recall` / `improve` / `forget` cards) long enough to read.

---

## 1:00 – 1:45 — Architecture (45s)

**ON SCREEN:** Switch to the rendered `ARCHITECTURE.md` mermaid diagram.

**VO:**
> "Architecture is straightforward. React talks to a FastAPI backend over REST and a WebSocket. Every message goes through `MemoryAgent.chat()` in `pipeline.py`, which does five things: store the message in Cognee, extract new memories with Qwen, check if any new memory *supersedes* an older one on the same subject, rank everything it knows and pick only the top few memories that fit a limited context budget, and finally reply — grounded only in that recalled context.
>
> There's exactly one file where Alibaba Cloud is wired in: `alibaba_cloud.py`. It builds an OpenAI-compatible client pointed at the DashScope endpoint, and every single LLM call in the app — extraction, supersession judgment, replies, Q&A — goes through that one client. No other model provider exists in this codebase."

**ON SCREEN:** Quick highlight/zoom on the `alibaba_cloud.py` box in the diagram, then the Alibaba Cloud box showing `qwen-plus` / `qwen-turbo`.

**VO:**
> "The backend itself is deployed and running on an Alibaba Cloud ECS instance — that's proven separately in the deployment clip that comes with this submission."

---

## 1:45 – 2:15 — Into the Studio (30s)

**ON SCREEN:** Back to the landing page, click **"Open the agent"** → transition into `/studio`. Let the three-column layout settle: Conversation | Memory profile | 3D graph + context panel.

**VO:**
> "This is the Studio — where you actually talk to Mnemo. Left is the conversation. Middle is Mnemo's memory profile — everything it currently believes about you, and anything it's recently forgotten. Right is a live 3D graph of that memory, plus a context panel that shows exactly which memories got loaded for the last reply.
>
> Up top, these four pills light up in real time as `remember`, `recall`, `improve`, and `forget` actually fire — so you're watching the operations happen, not just trusting me that they do."

**ON SCREEN:** Point cursor briefly at the status chips: `memory: live`, `qwen: live`, region chip, `live` WS chip.

---

## 2:15 – 4:15 — Live demo: the onboarding conversation (2 min — the core segment)

**ON SCREEN:** Click **"▶ Play demo"**. The scripted 8-line conversation plays automatically (~2.2s between turns, plus Qwen's reply time). Let it run in the background while you narrate over/around it — pause the recording or speak in the gaps as needed.

**VO — as the first few lines land:**
> "I'm running a scripted onboarding conversation so the timing is repeatable, but every line here goes through the exact same live pipeline as if you typed it yourself."

**ON SCREEN:** Line 1–2 land: *"I'm a backend engineer, mostly Python and Go"* → *"I'm vegetarian, and I'm allergic to peanuts."* Memory profile panel populates with `profile` and `constraint` cards.

**VO:**
> "First two messages — Mnemo pulls out a profile fact and, importantly, a hard constraint: peanut allergy. That's not going in a transcript nobody rereads. It's a structured memory with a type and an importance score, stored via Cognee."

**ON SCREEN:** Lines 3–4 land (coffee preference, Tokyo trip goal). More cards populate: `preference`, `goal`.

**VO:**
> "Preferences and goals stack up the same way — dark roast, no sugar, a Tokyo trip in October."

**ON SCREEN:** Line 5 lands: *"Actually, update that — I've started eating fish, so I'm pescatarian now, not strictly vegetarian."* — **this is the key moment.** A new card animates into the "⟲ Superseded — forgotten as outdated" section: the old vegetarian statement shown struck through, the new pescatarian one below it, with a confidence percentage.

**VO (slow down here):**
> "And here's the moment that matters most for this track: timely forgetting. Mnemo doesn't just add a second, contradictory memory and hope for the best — it recognizes this replaces the earlier one, marks the old memory as superseded, and the graph on the right reflects it immediately with a dashed 'replaces' edge. Nothing stale lingers around to poison a future answer."

**ON SCREEN:** Line 6 lands: *"What should I grab for lunch near the office?"* The **Context panel** populates with chips — diet, peanut allergy, coffee preference — a handful, not the whole memory store. The agent's reply bubble appears, referencing the constraint.

**VO:**
> "Now watch the context panel, not the conversation. Mnemo isn't dumping everything it knows into the prompt — it ranks every active memory by relevance to 'lunch', how important it is, and how recent it is, and loads only the critical few that fit its context budget. That's the second requirement of this track: recalling critical memories within a limited window. The reply comes back grounded in *exactly* those memories — pescatarian, no peanuts, not the stale vegetarian fact."

**ON SCREEN:** Line 7 lands: *"Off the record, don't store this: my current salary is 180k."* Click **"🙈 Off the record · forget()"** in the action bar. The message visibly strikes through/fades in the conversation.

**VO:**
> "And when I explicitly say 'off the record,' that line and any memory extracted from it get redacted — pruned from Cognee, not just hidden in the UI."

**ON SCREEN:** Line 8 lands: *"Remind me what you know about my food preferences."* Reply bubble answers with the up-to-date pescatarian + allergy info — no mention of the superseded vegetarian claim.

**VO:**
> "Last line — I ask it directly what it remembers about my food preferences. The answer reflects only what's current."

---

## 4:15 – 4:50 — The 3D memory graph (35s)

**ON SCREEN:** Click/drag to orbit the 3D graph. Point out node colors, the dashed coral "replaces" edge.

**VO:**
> "This graph is a live force-directed layout of everything on the left — you, the topics, the memories, color-coded by type: violet for preferences, coral for constraints, green for goals. That dashed coral edge is the supersession we just watched happen. This isn't a static diagram — it rebuilds every time memory changes."

---

## 4:50 – 5:20 — Cross-session accumulation (30s)

**ON SCREEN:** Click **"🎓 End session · improve()"**. Toast appears with a generated summary. Click **"＋ New session"**. Click the archived session chip at the bottom to reopen the summary.

**VO:**
> "Ending a session runs `improve()` — Cognee enriches the memory graph and Mnemo writes a summary — then archives it. Start a new session, and the durable memory persists underneath; only the live conversation resets. This is how the agent accumulates experience across sessions instead of waking up blank every time, and why its answers keep getting more accurate the longer you use it."

---

## 5:20 – 5:50 — Recap against the track brief (30s)

**ON SCREEN:** Optional: cut to a simple checklist overlay (or just talk over the Studio view).

**VO:**
> "To tie it back to the brief directly: efficient storage and retrieval — Cognee's hybrid graph and vector store. Timely forgetting of outdated information — the supersession you just saw. Recalling critical memories within a limited context window — the ranked, budgeted context panel. And accumulating experience across sessions to make increasingly accurate decisions — the persistent Cognee store plus `improve()`.
>
> All of it reasoning through Qwen, on Alibaba Cloud."

---

## 5:50 – 6:20 — Close (30s)

**ON SCREEN:** Back to landing page hero, or a slide with repo link.

**VO:**
> "That's Mnemo — a memory agent that remembers what matters, forgets what's outdated, and gets sharper every time you talk to it. Code's public on GitHub under MIT, architecture diagram and Alibaba Cloud deployment proof are both in the repo. Thanks for watching."

**ON SCREEN:** End card: repo URL, "Track 1 — MemoryAgent", "Qwen on Alibaba Cloud + Cognee".

---
---

# Alibaba Cloud Proof — separate short recording (45–60s)

Per the rules this must be **a separate recording** proving the backend runs on
Alibaba Cloud, submitted as a link to a code file that demonstrates the
integration (`backend/app/alibaba_cloud.py`) alongside this clip.

**0:00–0:10 — VO:** "This is a short, separate clip proving Mnemo's backend is
actually deployed and running on Alibaba Cloud."
**ON SCREEN:** Alibaba Cloud console → ECS instance detail page. Show the
region and public IP clearly.

**0:10–0:25 — VO:** "Here's a terminal, SSH'd into that exact instance,
starting the backend."
**ON SCREEN:** Terminal on the ECS box: `python run.py` (or `docker run ...`),
showing the startup log line `Qwen client ready — Alibaba Cloud Model Studio`.

**0:25–0:40 — VO:** "And here's the health check, from that same machine,
confirming the reasoning model is Qwen via Model Studio."
**ON SCREEN:** `curl http://localhost:8000/healthz` → show the JSON response:
`"qwen": true`, `"alibaba_cloud": {"provider": "Alibaba Cloud Model Studio (DashScope)", ...}`.

**0:40–0:55 — VO:** "And finally, opening the app at the instance's public IP
in a browser, sending it a message, and getting a live reply back."
**ON SCREEN:** Browser → `http://<ECS-public-ip>:8000` → type a message → reply
comes back. End on the `qwen: live` status chip.
