"""Claude (Anthropic) adapters: the duplicate judge and the website-change classifier.

Used only when ANTHROPIC_API_KEY is set. Production uses a small, fast model, and only on
inputs the deterministic step already shortlisted, so most contacts cost nothing. (The
website-change classifier was retired in production on 2026-09-28.)
"""

from __future__ import annotations

import json
import os
import re
from typing import Dict, List, Sequence

from ..dedup import Pair, RuleJudge
from ..models import Signal
from ..site_changes import DiffVerdict, RuleSiteClassifier, Snapshot

MODEL = "claude-haiku-4-5-20251001"  # production value

# example prompt, simplified
_JUDGE_SYSTEM = (
    "Each numbered item is one signal about a company or person. For each candidate pair, "
    "say whether both describe the SAME real-world happening (one job opening, one launch, "
    "one announcement) recorded twice. Different openings or different reports are not the "
    "same. When unsure, say no. Reply with JSON only: {\"duplicates\": [[i, j], ...]}."
)

# example prompt, simplified
_SITE_SYSTEM = (
    "You get a confirmed diff of a company's own website. Label each change with one of: "
    "new_work, new_service, new_hire, team_promotion, messaging_change, other. Never label "
    "hiring (handled elsewhere). A page rebuild is `other`. Summaries are one factual line "
    "of at most 14 words. Reply JSON only: {\"changes\": [{\"label\": ..., \"summary\": ..., "
    "\"confidence\": \"high|medium|low\"}]}."
)


def _client():
    import anthropic  # optional dependency, imported lazily

    return anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])


def _ask(system: str, user: str, max_tokens: int = 400) -> Dict:
    msg = _client().messages.create(model=MODEL, max_tokens=max_tokens, temperature=0,
                                    system=system, messages=[{"role": "user", "content": user}])
    text = "".join(getattr(b, "text", "") for b in msg.content)
    match = re.search(r"\{.*\}", text, re.DOTALL)
    try:
        return json.loads(match.group(0)) if match else {}
    except json.JSONDecodeError:
        return {}


class ClaudeDuplicateJudge:
    """Asks Claude which shortlisted pairs are the same happening."""

    def same_happening(self, items: Sequence[Signal], pairs: Sequence[Pair],
                       company: str) -> List[Pair]:
        lines = [f"[{i}] {s.type}: {s.summary[:200]}" for i, s in enumerate(items)]
        user = "ITEMS:\n" + "\n".join(lines) + "\n\nPAIRS:\n" + "\n".join(map(str, pairs))
        raw = _ask(_JUDGE_SYSTEM, user, 300).get("duplicates", [])
        return [(min(int(a), int(b)), max(int(a), int(b))) for a, b in raw]


class ClaudeSiteClassifier:
    """Labels a significant website diff. Only called after diff_snapshots passed it."""

    def classify(self, verdict: DiffVerdict, page: Snapshot) -> List[Dict]:
        user = f"PAGE: {page.url}\nKIND: {page.kind}\nDIFF: {json.dumps(verdict.facts)[:3000]}"
        return list(_ask(_SITE_SYSTEM, user, 700).get("changes", []))


def judge_from_env():
    """Claude judge if a key is configured, else the rule-based stand-in."""
    return ClaudeDuplicateJudge() if os.environ.get("ANTHROPIC_API_KEY") else RuleJudge()


def site_classifier_from_env():
    """Claude classifier if a key is configured, else the rule-based stand-in."""
    return ClaudeSiteClassifier() if os.environ.get("ANTHROPIC_API_KEY") else RuleSiteClassifier()
