"""Optional LLM-backed duplicate judge. Used only when ANTHROPIC_API_KEY is set.

The demo and tests never call this; they use `dedup.RuleJudge`.
"""

from __future__ import annotations

import json
import os
import re
from typing import List, Sequence

from .dedup import Pair
from .models import Signal

# example prompt, simplified
_SYSTEM = (
    "Each numbered item is one signal about a company or person. For each candidate pair, "
    "say whether both describe the SAME real-world happening (one job opening, one launch, "
    "one announcement) recorded twice. Different openings or different reports are not the "
    "same. When unsure, say no. Reply with JSON only: {\"duplicates\": [[i, j], ...]}."
)


class AnthropicJudge:
    """Asks a small Claude model which shortlisted pairs are duplicates."""

    def __init__(self, model: str = "claude-haiku-4-5-20251001") -> None:
        import anthropic  # imported lazily so the package has no hard dependency

        self._client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])
        self._model = model

    def same_happening(self, items: Sequence[Signal], pairs: Sequence[Pair],
                       company: str) -> List[Pair]:
        lines = [f"[{i}] {s.type}: {s.summary[:200]}" for i, s in enumerate(items)]
        user = "ITEMS:\n" + "\n".join(lines) + "\n\nPAIRS:\n" + "\n".join(map(str, pairs))
        msg = self._client.messages.create(
            model=self._model, max_tokens=300, system=_SYSTEM,
            messages=[{"role": "user", "content": user}],
        )
        text = "".join(getattr(b, "text", "") for b in msg.content)
        match = re.search(r"\{.*\}", text, re.DOTALL)
        if not match:
            return []
        try:
            raw = json.loads(match.group(0)).get("duplicates", [])
        except json.JSONDecodeError:
            return []
        return [(min(int(a), int(b)), max(int(a), int(b))) for a, b in raw]


def judge_from_env():
    """AnthropicJudge if a key is configured, else the rule-based judge."""
    if os.environ.get("ANTHROPIC_API_KEY"):
        return AnthropicJudge()
    from .dedup import RuleJudge

    return RuleJudge()
