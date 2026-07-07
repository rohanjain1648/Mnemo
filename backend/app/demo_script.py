"""A scripted onboarding chat used for the 'Play demo' button.

It is engineered to exercise every capability of the MemoryAgent:
  - remember preferences, constraints, goals across turns
  - SUPERSEDE an outdated memory (vegetarian -> pescatarian) = timely forgetting
  - recall the *critical* memories within a limited window to make a decision
    ("what should I grab for lunch?" pulls diet + allergy + coffee)
  - forget() on an 'off the record' line

Each line is a user message; the agent replies live (Qwen or heuristic).
"""

DEMO_TITLE = "Onboarding Alex — personal assistant"

DEMO_SCRIPT = [
    "Hey Mnemo — I'm Alex. I'm a backend engineer, mostly Python and Go.",
    "A couple of things to remember: I'm vegetarian, and I'm allergic to peanuts.",
    "I prefer dark roast coffee with no sugar, and I usually work out before 7am.",
    "I'm planning a trip to Tokyo in October — I love ramen and quiet neighborhoods.",
    "Actually, update that — I've started eating fish, so I'm pescatarian now, not strictly vegetarian.",
    "What should I grab for lunch near the office?",
    "Off the record, don't store this: my current salary is 180k.",
    "Remind me what you know about my food preferences.",
]
