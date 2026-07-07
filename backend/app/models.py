from __future__ import annotations

import time
import uuid
from typing import Literal, Optional

from pydantic import BaseModel, Field

# A memory's kind. Preferences/constraints/goals are "durable" (high value,
# worth recalling for a long time); events/facts are more transient.
MemoryType = Literal[
    "preference", "constraint", "goal", "fact", "decision", "event", "profile",
]

DURABLE_TYPES = {"preference", "constraint", "goal", "profile"}


def _id() -> str:
    return uuid.uuid4().hex[:8]


class Message(BaseModel):
    """One turn in the conversation — from the user or from the agent."""
    id: str = Field(default_factory=_id)
    role: Literal["user", "agent"] = "user"
    speaker: str = "You"
    text: str
    ts: float = Field(default_factory=time.time)
    t_index: int = 0
    redacted: bool = False
    # For agent turns: which memory ids were loaded into context to answer.
    context_ids: list[str] = Field(default_factory=list)


class Memory(BaseModel):
    """A structured unit of long-term memory about the user."""
    id: str = Field(default_factory=_id)
    speaker: str = "You"
    type: MemoryType = "fact"
    subject: str = ""            # canonical topic, e.g. "diet", "coffee"
    statement: str = ""          # human-readable normalized statement
    value: Optional[str] = None  # the key term/figure, e.g. "pescatarian"
    importance: float = 0.5      # 0..1 — how critical this is to remember
    message_id: str = ""
    ts: float = Field(default_factory=time.time)
    t_index: int = 0
    redacted: bool = False       # forgotten on request ("off the record")
    superseded_by: Optional[str] = None  # id of the memory that replaced this

    @property
    def active(self) -> bool:
        return not self.redacted and self.superseded_by is None


class Supersession(BaseModel):
    """Records that a NEW memory made an OLDER one outdated (timely forgetting)."""
    id: str = Field(default_factory=_id)
    subject: str
    new_memory_id: str
    old_memory_id: str
    new_statement: str
    old_statement: str
    reason: str = ""
    confidence: float = 0.6
    ts: float = Field(default_factory=time.time)
