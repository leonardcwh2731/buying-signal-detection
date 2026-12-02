"""Website change signals: diff two snapshots of a key page, then classify the change.

The diff is the cost gate. It is deterministic and decides whether anything meaningful
changed; only a meaningful change reaches the classifier. Two modes:

* SET diff for listing pages (case studies, services) and team pages: compare the item
  set, ignore the prose around it. Added items, removed items, and on team pages a
  same-name role change (a promotion).
* TEXT diff for prose pages (about): word-level change with a significance floor, so a
  copyright year tick or a rotating quote stops here.

A site rebuild changes everything at once. Instead of emitting dozens of false "new" items
it returns a single redesign verdict, which is never promoted to a signal.

This demo is static-only: snapshots are pre-fetched fixtures. Production escalated to a
headless browser when a page was a script shell, and retired the step on 2026-09-28.
"""

from __future__ import annotations

import difflib
import re
from dataclasses import dataclass, field
from datetime import date
from typing import Dict, List, Optional, Protocol

from .models import SITE_CHANGE, Signal

MIN_CHANGED_WORDS = 25  # production value
MIN_CHANGED_RATIO = 0.08  # production value
REDESIGN_TEXT_RATIO = 0.80  # production value
REDESIGN_ITEM_TURNOVER = 0.70  # production value
REDESIGN_MIN_ITEMS = 5  # production value

_STOP = frozenset("the a an and or for in on of to with is are was by at from our we you "
                  "your their it this that as be has have will".split())


@dataclass
class Snapshot:
    """One fetch of one page. `items` maps item key -> label; `people` maps name -> role."""

    url: str
    kind: str  # case_studies | services | team | about
    text: str = ""
    items: Dict[str, str] = field(default_factory=dict)
    people: Dict[str, str] = field(default_factory=dict)


@dataclass
class DiffVerdict:
    """Outcome of comparing two snapshots."""

    significant: bool
    redesign: bool = False
    mode: str = ""
    facts: Dict = field(default_factory=dict)
    reason: str = ""


def _content_words(text: str) -> List[str]:
    return [w for w in re.findall(r"[\w'-]+", (text or "").lower()) if w not in _STOP]


def _turnover(prev: Dict, curr: Dict) -> float:
    union = set(prev) | set(curr)
    return 0.0 if not union else 1.0 - len(set(prev) & set(curr)) / len(union)


def _norm_role(role: str) -> str:
    return " ".join(re.sub(r"[^a-z0-9 ]+", " ", (role or "").lower()).split())


def diff_snapshots(prev: Optional[Snapshot], curr: Snapshot) -> DiffVerdict:
    """Compare two snapshots of one page and say whether the change matters."""
    if prev is None:
        return DiffVerdict(False, reason="baseline (first snapshot)")

    if curr.kind in ("team", "case_studies", "services"):
        before = prev.people if curr.kind == "team" else prev.items
        after = curr.people if curr.kind == "team" else curr.items
        turnover = _turnover(before, after)
        if len(after) >= REDESIGN_MIN_ITEMS and turnover > REDESIGN_ITEM_TURNOVER:
            return DiffVerdict(True, True, "set", {"turnover": round(turnover, 2)},
                               f"redesign: {turnover:.0%} of items replaced")
        added = {k: v for k, v in after.items() if k not in before}
        removed = {k: v for k, v in before.items() if k not in after}
        promoted = {}
        if curr.kind == "team":
            promoted = {n: (before[n], after[n]) for n in after
                        if n in before and _norm_role(before[n]) != _norm_role(after[n])}
        if not (added or removed or promoted):
            return DiffVerdict(False, mode="set", reason="item set unchanged")
        facts = {"added": added, "removed": removed, "promoted": promoted}
        return DiffVerdict(True, False, "set", facts,
                           f"{len(added)} added, {len(removed)} removed, "
                           f"{len(promoted)} role changes")

    if prev.text == curr.text:
        return DiffVerdict(False, mode="text", reason="text identical")
    pw, cw = _content_words(prev.text), _content_words(curr.text)
    added: List[str] = []
    removed_n = 0
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(a=pw, b=cw, autojunk=False).get_opcodes():
        if tag in ("replace", "delete"):
            removed_n += i2 - i1
        if tag in ("replace", "insert"):
            added += cw[j1:j2]
    changed = len(added) + removed_n
    ratio = changed / max(len(pw), len(cw), 1)
    facts = {"changed_words": changed, "ratio": round(ratio, 2), "sample": " ".join(added[:20])}
    if ratio > REDESIGN_TEXT_RATIO:
        return DiffVerdict(True, True, "text", facts, f"redesign: {ratio:.0%} rewritten")
    if changed >= MIN_CHANGED_WORDS or ratio >= MIN_CHANGED_RATIO:
        return DiffVerdict(True, False, "text", facts, f"{changed} words changed ({ratio:.0%})")
    return DiffVerdict(False, False, "text", facts,
                       f"noise: {changed} words changed ({ratio:.0%})")


class SiteChangeClassifier(Protocol):
    """Turns a significant diff into labelled changes: [{label, summary, confidence}]."""

    def classify(self, verdict: DiffVerdict, page: Snapshot) -> List[Dict]: ...


class RuleSiteClassifier:
    """Deterministic labeller for set diffs; prose diffs get a low-confidence label.

    Production used one small LLM call here, and only on diffs the engine already passed.
    """

    _LABELS = {"case_studies": "new_work", "services": "new_service"}

    def classify(self, verdict: DiffVerdict, page: Snapshot) -> List[Dict]:
        if verdict.redesign:
            return [{"label": "redesign", "summary": "Site was rebuilt", "confidence": "low"}]
        out: List[Dict] = []
        if verdict.mode == "set":
            for name, role in verdict.facts.get("added", {}).items():
                if page.kind == "team":
                    out.append({"label": "new_hire", "summary": f"New on the team: {name}, {role}",
                                "confidence": "high"})
                else:
                    label = self._LABELS.get(page.kind, "new_item")
                    noun = "case study" if page.kind == "case_studies" else "service"
                    out.append({"label": label, "summary": f"Added {noun}: {role}",
                                "confidence": "high"})
            for name, (old, new) in verdict.facts.get("promoted", {}).items():
                out.append({"label": "team_promotion",
                            "summary": f"{name} moved from {old} to {new}", "confidence": "high"})
        else:
            sample = verdict.facts.get("sample", "")
            out.append({"label": "messaging_change",
                        "summary": f"Rewrote their about page: {sample[:80]}",
                        "confidence": "medium"})
        return out


PROMOTABLE_CONFIDENCE = frozenset({"high", "medium"})


def site_signals(
    prev: Optional[Snapshot], curr: Snapshot, classifier: SiteChangeClassifier, today: date
) -> List[Signal]:
    """Diff, classify, and keep only promotable changes (no redesigns, no low confidence)."""
    verdict = diff_snapshots(prev, curr)
    if not verdict.significant or verdict.redesign:
        return []
    out = []
    for change in classifier.classify(verdict, curr):
        if change.get("confidence") not in PROMOTABLE_CONFIDENCE:
            continue
        out.append(Signal(type=SITE_CHANGE, summary=change["summary"], event_date=today,
                          detected_on=today, source="website", url=curr.url,
                          event_type=change["label"]))
    return out
