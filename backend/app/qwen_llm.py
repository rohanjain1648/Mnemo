"""Qwen (on Alibaba Cloud Model Studio) — the agent's reasoning engine.

Four jobs:
  1. extract_memories   — fast, per-message structured memory extraction
  2. judge_supersession — decide if a new memory makes an old one outdated
  3. agent_reply        — the assistant's grounded, memory-aware response
  4. answer_question    — Q&A over the user's accumulated memory

Everything degrades to deterministic heuristics when no DASHSCOPE_API_KEY is
set, so the agent always runs for a demo (offline, no cloud calls).

All LLM calls go through the Alibaba Cloud client built in `alibaba_cloud.py`.
"""
from __future__ import annotations

import json
import logging
import re
from typing import List, Optional

from . import alibaba_cloud
from .config import settings
from .models import Memory, Supersession

log = logging.getLogger("mnemo.qwen")

_client = alibaba_cloud.make_qwen_client()


def qwen_ready() -> bool:
    return _client is not None


async def _chat_json(model: str, system: str, user: str, temperature: float = 0.2) -> dict:
    """Call Qwen with JSON mode and parse the result defensively."""
    assert _client is not None
    resp = await _client.chat.completions.create(
        model=model,
        temperature=temperature,
        response_format={"type": "json_object"},
        messages=[
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
    )
    content = resp.choices[0].message.content or "{}"
    try:
        return json.loads(content)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", content, re.S)
        return json.loads(match.group(0)) if match else {}


async def _chat_text(model: str, system: str, user: str, temperature: float = 0.4) -> str:
    assert _client is not None
    resp = await _client.chat.completions.create(
        model=model,
        temperature=temperature,
        messages=[
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
    )
    return (resp.choices[0].message.content or "").strip()


# --------------------------------------------------------------------------- #
#  1. Memory extraction  (fast model: qwen-turbo)
# --------------------------------------------------------------------------- #
_EXTRACT_SYS = (
    "You are the memory extractor for a personal assistant with long-term memory. "
    "From a single user message, extract durable facts worth remembering about the "
    "user. Return JSON: {\"memories\":[{\"type\":..,\"subject\":..,\"statement\":..,"
    "\"value\":..,\"importance\":0-1}]}. "
    "type is one of: preference, constraint, goal, fact, decision, event, profile. "
    "subject is a short canonical topic (e.g. 'diet', 'coffee', 'work', 'travel'). "
    "statement is a concise normalized restatement in third person ('User is ...'). "
    "value is the key term/figure or null. importance is how critical this is to "
    "remember long-term (allergies/constraints/strong preferences high; small talk low). "
    "Extract 0-3 memories. Skip pure pleasantries and questions (return empty list)."
)


async def extract_memories(speaker: str, text: str, t_index: int, msg_id: str) -> List[Memory]:
    if qwen_ready():
        try:
            data = await _chat_json(
                settings.qwen_fast_model, _EXTRACT_SYS, f"User message: {text}"
            )
            out = []
            for m in data.get("memories", [])[:3]:
                mtype = (m.get("type") or "fact").lower()
                out.append(
                    Memory(
                        speaker=speaker,
                        type=mtype if mtype in {
                            "preference", "constraint", "goal", "fact",
                            "decision", "event", "profile",
                        } else "fact",
                        subject=(m.get("subject") or "general").lower().strip(),
                        statement=m.get("statement") or text,
                        value=m.get("value"),
                        importance=_clamp(m.get("importance"), _default_importance(mtype)),
                        message_id=msg_id,
                        t_index=t_index,
                    )
                )
            return out
        except Exception as e:
            log.warning("extract_memories qwen error: %s", e)
    return _heuristic_memories(speaker, text, t_index, msg_id)


# --------------------------------------------------------------------------- #
#  2. Supersession — timely forgetting of outdated info  (reasoning model)
# --------------------------------------------------------------------------- #
_SUPERSEDE_SYS = (
    "You maintain a personal assistant's long-term memory. Decide whether a NEW "
    "memory makes any PRIOR memory about the same subject OUTDATED (a changed "
    "preference, a lifted or altered constraint, an updated fact, a reversed "
    "decision). Only flag genuine replacements, not additional detail. Return JSON: "
    "{\"supersedes\": null} OR "
    "{\"supersedes\":{\"old_id\":\"..\",\"reason\":\"..\",\"confidence\":0-1}}."
)


async def judge_supersession(new_mem: Memory, priors: List[Memory]) -> Optional[Supersession]:
    if not priors:
        return None
    if qwen_ready():
        try:
            prior_lines = "\n".join(
                f"- id={p.id} {p.statement} (value={p.value})" for p in priors
            )
            data = await _chat_json(
                settings.qwen_model,
                _SUPERSEDE_SYS,
                f"NEW memory: {new_mem.statement} (value={new_mem.value})\n"
                f"SUBJECT: {new_mem.subject}\nPRIOR memories:\n{prior_lines}",
            )
            s = data.get("supersedes")
            if not s:
                return None
            old = next((p for p in priors if p.id == s.get("old_id")), priors[-1])
            return _make_supersession(
                new_mem, old, s.get("reason", ""), float(s.get("confidence", 0.7))
            )
        except Exception as e:
            log.warning("judge_supersession qwen error: %s", e)
    return _heuristic_supersession(new_mem, priors)


# --------------------------------------------------------------------------- #
#  3. Agent reply — grounded in recalled memory  (reasoning model)
# --------------------------------------------------------------------------- #
_AGENT_SYS = (
    "You are Mnemo, a warm, concise personal assistant with persistent long-term "
    "memory. You are given the RECALLED MEMORIES most relevant to the user's "
    "message (already selected to fit a limited context window). Use them to give "
    "a personalized, helpful reply and to make good decisions/recommendations. "
    "Naturally reference what you remember when relevant, but do not list memories "
    "mechanically. If the memories don't cover something, say what you'd like to "
    "learn. Keep replies to 1-4 sentences."
)


async def agent_reply(user_text: str, context: List[Memory], history: List[str] = None) -> str:
    if qwen_ready():
        try:
            mem_block = _format_memories(context) or "(no memories recalled yet)"
            hist_block = "\n".join(history[-6:]) if history else "(start of conversation)"
            return await _chat_text(
                settings.qwen_model,
                _AGENT_SYS,
                f"RECALLED MEMORIES (your working context):\n{mem_block}\n\n"
                f"RECENT CONVERSATION:\n{hist_block}\n\n"
                f"USER: {user_text}\n\nReply as Mnemo:",
            )
        except Exception as e:
            log.warning("agent_reply qwen error: %s", e)
    return _heuristic_reply(user_text, context)


_QA_SYS = (
    "You are Mnemo, a personal assistant. Answer the user's question using ONLY the "
    "supplied memories (+ retrieved context). Be concise and cite what you remember. "
    "If the memory does not contain the answer, say so."
)


async def answer_question(question: str, memories: List[Memory], cognee_context: str = "") -> str:
    if qwen_ready():
        try:
            mem_block = _format_memories(memories) or "(no memories yet)"
            return await _chat_text(
                settings.qwen_model,
                _QA_SYS,
                f"MEMORIES:\n{mem_block}\n\n"
                f"RETRIEVED CONTEXT (Cognee):\n{cognee_context or '(none)'}\n\n"
                f"QUESTION: {question}",
                temperature=0.2,
            )
        except Exception as e:
            log.warning("answer_question qwen error: %s", e)
    return _heuristic_answer(question, memories)


# --------------------------------------------------------------------------- #
#  Helpers
# --------------------------------------------------------------------------- #
def _format_memories(memories: List[Memory]) -> str:
    return "\n".join(
        f"- [{m.type}/{m.subject}] {m.statement}"
        + (f" (value={m.value})" if m.value else "")
        for m in memories
    )


def _default_importance(mtype: str) -> float:
    return {
        "constraint": 0.9, "profile": 0.9, "preference": 0.8, "goal": 0.75,
        "decision": 0.7, "fact": 0.5, "event": 0.4,
    }.get(mtype, 0.5)


def _clamp(v, default: float) -> float:
    try:
        return max(0.0, min(1.0, float(v)))
    except (TypeError, ValueError):
        return default


def _make_supersession(new_mem: Memory, old: Memory, reason: str, confidence: float) -> Supersession:
    return Supersession(
        subject=new_mem.subject,
        new_memory_id=new_mem.id, old_memory_id=old.id,
        new_statement=new_mem.statement, old_statement=old.statement,
        reason=reason, confidence=confidence,
    )


# --------------------------------------------------------------------------- #
#  Heuristic fallbacks (no API key required)
# --------------------------------------------------------------------------- #
_CONSTRAINT_RE = re.compile(
    r"\b(allergic|allergy|can'?t eat|cannot eat|avoid|intoleran|vegetarian|vegan|"
    r"pescatarian|gluten|lactose|no (dairy|meat|nuts|sugar))\b", re.I)
_PREF_RE = re.compile(
    r"\b(prefer|i like|i love|i enjoy|favou?rite|i hate|i don'?t like|usually|"
    r"i always|no sugar|dark roast)\b", re.I)
_GOAL_RE = re.compile(
    r"\b(planning|i want to|i'?d like to|my goal|learning|trip to|save up|training for)\b", re.I)
_PROFILE_RE = re.compile(
    r"\b(my name is|i'?m a|i am a|i work as|i'?m an|engineer|designer|developer|"
    r"i live in|based in)\b", re.I)
_DECISION_RE = re.compile(r"\b(decided|going with|i'?ll go with|let'?s do|chose)\b", re.I)
_CHANGE_RE = re.compile(
    r"\b(no longer|not anymore|used to|these days|now i|actually|instead|switched|"
    r"changed|stopped|started|updated?)\b", re.I)
_MONEY_RE = re.compile(r"\$\s?\d[\d,\.]*\s?(k|thousand|million|m)?", re.I)

_UNITS = {"zero":0,"one":1,"two":2,"three":3,"four":4,"five":5,"six":6,"seven":7,
          "eight":8,"nine":9,"ten":10,"eleven":11,"twelve":12,"thirteen":13,
          "fourteen":14,"fifteen":15,"sixteen":16,"seventeen":17,"eighteen":18,"nineteen":19}
_TENS = {"twenty":20,"thirty":30,"forty":40,"fifty":50,"sixty":60,"seventy":70,
         "eighty":80,"ninety":90}
_SCALES = {"hundred":100,"thousand":1_000,"million":1_000_000}


def _spoken_number(text: str) -> Optional[float]:
    total = current = 0
    found = False
    for w in re.findall(r"[a-z]+", text.lower()):
        if w in _UNITS:
            current += _UNITS[w]; found = True
        elif w in _TENS:
            current += _TENS[w]; found = True
        elif w == "hundred":
            current = (current or 1) * 100; found = True
        elif w in ("thousand", "million"):
            current = (current or 1) * _SCALES[w]; total += current; current = 0; found = True
    return (total + current) if found else None


def _num(s: Optional[str]) -> Optional[float]:
    if not s:
        return None
    m = re.search(r"\d[\d,\.]*", s.replace(",", ""))
    if m:
        v = float(m.group(0))
        if re.search(r"\bk\b|thousand", s, re.I):
            v *= 1_000
        if re.search(r"\bm\b|million", s, re.I):
            v *= 1_000_000
        return v
    return _spoken_number(s)


def _heuristic_memories(speaker, text, t_index, msg_id) -> List[Memory]:
    memories: List[Memory] = []

    def add(mtype, subject, value=None):
        memories.append(Memory(
            speaker=speaker, type=mtype, subject=subject, statement=text.strip(),
            value=value, importance=_default_importance(mtype),
            message_id=msg_id, t_index=t_index,
        ))

    if _CONSTRAINT_RE.search(text):
        add("constraint", "diet" if re.search(r"eat|diet|veg|nut|dairy|gluten|allerg", text, re.I) else "constraint")
    if _PREF_RE.search(text):
        add("preference", _guess_subject(text))
    if _GOAL_RE.search(text):
        add("goal", "travel" if re.search(r"trip|travel|tokyo|visit", text, re.I) else "goal")
    if _PROFILE_RE.search(text):
        add("profile", "work" if re.search(r"work|engineer|developer|designer", text, re.I) else "profile")
    if _DECISION_RE.search(text):
        add("decision", _guess_subject(text))
    m = _MONEY_RE.search(text)
    if m and not memories:
        add("fact", "money", value=m.group(0))
    if not memories and len(text.split()) > 4 and "?" not in text:
        add("fact", _guess_subject(text))
    return memories


def _guess_subject(text: str) -> str:
    t = text.lower()
    for kw, subj in (
        ("coffee", "coffee"), ("tea", "coffee"), ("ramen", "food"), ("food", "food"),
        ("lunch", "food"), ("work", "work"), ("code", "work"), ("python", "work"),
        ("gym", "fitness"), ("workout", "fitness"), ("run", "fitness"),
        ("trip", "travel"), ("travel", "travel"), ("music", "music"),
    ):
        if kw in t:
            return subj
    return "general"


def _heuristic_supersession(new_mem: Memory, priors: List[Memory]) -> Optional[Supersession]:
    # 1) numeric change on the same subject
    nv = _num(new_mem.value) or _num(new_mem.statement)
    for p in reversed(priors):
        pv = _num(p.value) or _num(p.statement)
        if nv is not None and pv is not None and abs(pv - nv) / max(pv, nv) > 0.1:
            return _make_supersession(
                new_mem, p, f"Value changed from {p.value or pv:,.0f} to {new_mem.value or nv:,.0f}.", 0.8
            )
    # 2) an explicit change-of-mind phrase supersedes the most recent prior on the subject
    if _CHANGE_RE.search(new_mem.statement):
        return _make_supersession(
            new_mem, priors[-1],
            "User signalled this replaces earlier information on the same subject.", 0.7,
        )
    return None


def _heuristic_reply(user_text: str, context: List[Memory]) -> str:
    q = user_text.lower()
    if "?" in user_text or any(w in q for w in ("what", "should", "recommend", "which", "where")):
        if context:
            facts = "; ".join(m.statement for m in context[:3])
            return (f"Based on what I remember ({facts}), here's my take — but set "
                    f"DASHSCOPE_API_KEY for a full Qwen-powered answer.")
        return "I don't have enough in memory yet to answer that well. Tell me more and I'll remember it."
    if context:
        return f"Got it — I'll remember that. (I already know: {context[0].statement})"
    return "Got it — I'll remember that."


def _heuristic_answer(question: str, memories: List[Memory]) -> str:
    q = question.lower()
    pool = [m for m in memories if m.active]
    if any(w in q for w in ("prefer", "like", "favorite", "favourite")):
        c = [m for m in pool if m.type == "preference"]
        return ("Preferences:\n" + "\n".join(f"• {m.statement}" for m in c)) if c else "No preferences captured yet."
    if any(w in q for w in ("allerg", "can't", "avoid", "constraint", "diet")):
        c = [m for m in pool if m.type == "constraint"]
        return ("Constraints:\n" + "\n".join(f"• {m.statement}" for m in c)) if c else "No constraints captured yet."
    if any(w in q for w in ("goal", "plan", "trip", "want")):
        c = [m for m in pool if m.type == "goal"]
        return ("Goals:\n" + "\n".join(f"• {m.statement}" for m in c)) if c else "No goals captured yet."
    return f"I'm holding {len(pool)} memories about you. (Set DASHSCOPE_API_KEY for full natural-language answers.)"
