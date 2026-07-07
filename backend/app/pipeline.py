"""MemoryAgent — the agent loop for Mnemo.

For each user message:
  1. remember()      -> store in Cognee (durable graph + vector) + extract memories
  2. supersede       -> detect & forget outdated memories on the same subject
  3. recall (budget) -> select the most critical memories that fit the context window
  4. respond         -> Qwen generates a grounded, memory-aware reply
  5. broadcast        -> stream messages, memories, the recalled context, and the graph

Across sessions the Cognee store persists, so the agent accumulates experience
and its decisions get more accurate the more it learns about the user.
"""
from __future__ import annotations

import logging
import re
import time
from typing import Dict, List, Optional

from . import alibaba_cloud, qwen_llm
from .config import settings
from .memory import memory
from .models import DURABLE_TYPES, Memory, Message, Supersession
from .ws_manager import WSManager

log = logging.getLogger("mnemo.agent")

_STOP = {
    "the", "a", "an", "and", "or", "but", "to", "of", "in", "on", "for", "with",
    "i", "you", "me", "my", "your", "is", "am", "are", "was", "were", "it", "this",
    "that", "what", "should", "would", "could", "do", "did", "have", "has", "get",
    "at", "by", "be", "as", "so", "if", "then", "we", "our",
}


def _tokens(text: str) -> set:
    return {w for w in re.findall(r"[a-z0-9]+", text.lower()) if w not in _STOP and len(w) > 2}


class MemoryAgent:
    def __init__(self, ws: WSManager) -> None:
        self.ws = ws
        self.session_id = f"sess_{int(time.time())}"
        self.title = "New session"
        self.messages: List[Message] = []
        self.memories: List[Memory] = []
        self.supersessions: List[Supersession] = []
        self.archive: Dict[str, dict] = {}  # prior sessions (cross-session recall)

    # ------------------------------------------------------------------ chat
    async def chat(self, speaker: str, text: str) -> dict:
        text = text.strip()
        if not text:
            return {"ok": False}

        # 1. user message
        t_index = len(self.messages)
        user_msg = Message(role="user", speaker=speaker or "You", text=text, t_index=t_index)
        self.messages.append(user_msg)
        await self.ws.broadcast("message", user_msg.model_dump())
        await self._flash_op("remember")
        await memory.remember(f"[{user_msg.ts:.0f}] {speaker}: {text}")

        # 2. extract + store new memories, forgetting outdated ones as we go
        new_memories = await qwen_llm.extract_memories(speaker, text, t_index, user_msg.id)
        for m in new_memories:
            priors = [
                p for p in self.memories
                if p.subject == m.subject and p.active and p.id != m.id
            ]
            self.memories.append(m)
            await self.ws.broadcast("memory", m.model_dump())
            if priors:
                await self._flash_op("recall")
                s = await qwen_llm.judge_supersession(m, priors)
                if s:
                    old = next((p for p in self.memories if p.id == s.old_memory_id), None)
                    if old:
                        old.superseded_by = m.id
                    self.supersessions.append(s)
                    await self._flash_op("forget")
                    await self.ws.broadcast("supersede", s.model_dump())

        # 3. context-budgeted recall — the "critical memories within a limited window"
        context = self.select_context(text)
        await self._flash_op("recall")
        await self.ws.broadcast("context", {
            "query": text,
            "memories": [
                {"id": m.id, "type": m.type, "subject": m.subject,
                 "statement": m.statement, "value": m.value}
                for m in context
            ],
        })

        # 4. agent reply, grounded in the recalled memories
        history = [f"{msg.speaker}: {msg.text}" for msg in self.messages[-6:]]
        reply = await qwen_llm.agent_reply(text, context, history)
        agent_msg = Message(
            role="agent", speaker="Mnemo", text=reply,
            t_index=len(self.messages), context_ids=[m.id for m in context],
        )
        self.messages.append(agent_msg)
        await self.ws.broadcast("message", agent_msg.model_dump())

        # 5. graph + stats
        await self.ws.broadcast("graph", self.build_graph())
        await self.ws.broadcast("stats", self.stats())

        return {"ok": True, "reply": reply,
                "memories": [m.model_dump() for m in new_memories],
                "context": [m.id for m in context]}

    async def ask(self, question: str) -> str:
        await self._flash_op("recall")
        context = self.select_context(question)
        cognee_ctx = await memory.recall(question, kind="graph")
        answer = await qwen_llm.answer_question(question, context, cognee_ctx)
        await self.ws.broadcast("answer", {"question": question, "answer": answer})
        return answer

    async def forget_last_offrecord(self) -> Optional[str]:
        """Redact the most recent 'off the record' message + its memories."""
        target = None
        for msg in reversed(self.messages):
            if msg.role == "user" and any(
                k in msg.text.lower()
                for k in ("off the record", "don't store", "do not store", "between us", "forget this")
            ):
                target = msg
                break
        if target is None:
            target = next((m for m in reversed(self.messages) if m.role == "user"), None)
        if target is None:
            return None

        target.redacted = True
        for m in self.memories:
            if m.message_id == target.id:
                m.redacted = True
        await self._flash_op("forget")
        await memory.forget(scope="item")
        await self.ws.broadcast("forget", {"message_id": target.id, "text": target.text})
        await self.ws.broadcast("graph", self.build_graph())
        await self.ws.broadcast("stats", self.stats())
        return target.text

    async def end_session_learn(self) -> dict:
        """Continual learning: enrich the graph + summarize + archive the session."""
        await self._flash_op("improve")
        await memory.improve()
        summary = await qwen_llm.answer_question(
            "Summarize what you've learned about the user this session: preferences, "
            "constraints, goals, and anything that changed.",
            [m for m in self.memories if m.active],
        )
        self.archive[self.session_id] = {
            "title": self.title,
            "session_id": self.session_id,
            "summary": summary,
            "memories": [m.model_dump() for m in self.memories if m.active],
            "ended": time.time(),
        }
        await self.ws.broadcast("session_ended", {"summary": summary, "session_id": self.session_id})
        return {"summary": summary}

    async def new_session(self, title: str = "New session") -> None:
        self.session_id = f"sess_{int(time.time())}"
        self.title = title
        self.messages.clear()
        self.memories.clear()
        self.supersessions.clear()
        await self.ws.broadcast("reset", {"session_id": self.session_id, "title": title})
        await self.ws.broadcast("stats", self.stats())

    # ------------------------------------------------------- context selection
    def select_context(self, query: str, budget: Optional[int] = None) -> List[Memory]:
        """Rank active memories by relevance x importance x recency; keep top-K.

        This is the core of "recalling critical memories within a limited context
        window": rather than dumping the whole store into the prompt, the agent
        scores every memory and loads only the `context_budget` most useful ones.
        """
        budget = budget or settings.context_budget
        active = [m for m in self.memories if m.active]
        if not active:
            return []
        qtok = _tokens(query)
        now_t = max((m.t_index for m in active), default=0) + 1

        def score(m: Memory) -> float:
            mtok = _tokens(m.statement + " " + m.subject + " " + (m.value or ""))
            overlap = len(qtok & mtok)
            relevance = overlap + (1.5 if m.subject in qtok else 0.0)
            recency = 1.0 - 0.5 * ((now_t - m.t_index) / now_t)  # 1.0 newest -> ~0.5 oldest
            durable = 0.3 if m.type in DURABLE_TYPES else 0.0
            return (relevance + 1.0) * (0.5 + m.importance) * recency + durable

        return sorted(active, key=score, reverse=True)[:budget]

    # --------------------------------------------------------------- helpers
    def build_graph(self) -> dict:
        nodes: Dict[str, dict] = {}
        edges: List[dict] = []

        def node(nid, label, group, **extra):
            nodes[nid] = {"id": nid, "label": label, "group": group, **extra}

        node("user::you", "You", "user")
        visible = [m for m in self.memories if not m.redacted]
        for m in visible:
            subj = f"subj::{m.subject}"
            if subj not in nodes:
                node(subj, m.subject, "subject")
            mid = f"mem::{m.id}"
            label = (m.value or m.statement)[:42]
            stale = m.superseded_by is not None
            node(mid, label, m.type, title=m.statement, importance=m.importance,
                 conflict=stale)
            edges.append({"from": "user::you", "to": mid, "label": "remembers"})
            edges.append({"from": mid, "to": subj, "label": m.subject})

        # "replaces" edges from a new memory to the outdated one it forgot
        for s in self.supersessions:
            new_id, old_id = f"mem::{s.new_memory_id}", f"mem::{s.old_memory_id}"
            if new_id in nodes and old_id in nodes:
                edges.append({"from": new_id, "to": old_id,
                              "label": "⟲ replaces", "contradiction": True})
        return {"nodes": list(nodes.values()), "edges": edges}

    def stats(self) -> dict:
        active = [m for m in self.memories if m.active]
        return {
            "session_id": self.session_id,
            "title": self.title,
            "messages": len(self.messages),
            "memories": len(active),
            "preferences": len([m for m in active if m.type == "preference"]),
            "constraints": len([m for m in active if m.type == "constraint"]),
            "superseded": len(self.supersessions),
            "archived_sessions": len(self.archive),
        }

    def snapshot(self) -> dict:
        return {
            "stats": self.stats(),
            "memory": memory.status(),
            "qwen": qwen_llm.qwen_ready(),
            "alibaba": alibaba_cloud.describe(),
            "messages": [m.model_dump() for m in self.messages if not m.redacted],
            "memories": [m.model_dump() for m in self.memories if not m.redacted],
            "supersessions": [s.model_dump() for s in self.supersessions],
            "graph": self.build_graph(),
            "archive": list(self.archive.values()),
        }

    async def _flash_op(self, op: str) -> None:
        await self.ws.broadcast("op", {"op": op})
