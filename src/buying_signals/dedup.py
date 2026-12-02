"""Cross-source de-duplication: one real-world happening appears once.

The same event can arrive three ways: the contact posts "we're hiring a brand designer",
the same opening shows up in the job postings, and two outlets cover one launch. Listed
twice, one happening reads as two and the card looks padded.

Word overlap alone cannot decide this. Two articles about one launch can share fewer
words than two articles about different quarterly reports. So the work is split:

1. A cheap, deterministic SHORTLIST of candidate pairs (same URL, a job title quoted in
   a post, or word overlap above a low floor).
2. A JUDGE decides each shortlisted pair. Production asks a small LLM. The demo uses a
   rule-based stand-in. Most contacts have no candidate pairs, so most pay nothing.
3. For each confirmed pair the weaker copy is dropped by a fixed precedence.

Only shortlisted pairs may drop a signal, whatever the judge returns, and any judge
failure returns the input unchanged: a duplicate line is a cosmetic flaw, a crash would
cost the contact their whole card.
"""

from __future__ import annotations

import re
from typing import Iterable, List, Protocol, Sequence, Set, Tuple

from .models import COMPANY_NEWS, HIRING, LINKEDIN_POST, SITE_CHANGE, Signal

PAIR_FLOOR = 0.25  # production value: a shortlist threshold, never a verdict
MIN_TOKENS = 3  # production value

# Higher survives. The most first-party, specific record of the happening wins.
PRECEDENCE = {HIRING: 4, LINKEDIN_POST: 3, COMPANY_NEWS: 2, SITE_CHANGE: 1}

_STOP = {"the", "a", "an", "and", "or", "for", "in", "on", "of", "to", "with", "is", "are",
         "by", "at", "from", "its", "has", "this", "that", "we", "our", "new", "now", "as",
         "it", "be", "will", "were", "hiring", "first", "look", "re"}

Pair = Tuple[int, int]


def tokens(text: str) -> Set[str]:
    """Lower-case content words."""
    return set(re.sub(r"[^a-z0-9 ]", " ", (text or "").lower()).split()) - _STOP


def overlap(a: str, b: str) -> float:
    """Shared words over the shorter side. Shortlisting heuristic only."""
    ta, tb = tokens(a), tokens(b)
    if len(ta) < MIN_TOKENS or len(tb) < MIN_TOKENS:
        return 0.0
    return len(ta & tb) / min(len(ta), len(tb))


def _same_url(a: Signal, b: Signal) -> bool:
    """Same link = same item, except two website changes: their URL is the page,
    and one page can hold several different changes."""
    if a.type == SITE_CHANGE and b.type == SITE_CHANGE:
        return False
    return bool(a.url) and a.url == b.url


def _job_title_inside(job: Signal, other: Signal) -> bool:
    if job.type != HIRING:
        return False
    title = tokens(job.extra.get("job_title", ""))
    return len(title) >= 2 and title <= tokens(other.summary)


def candidate_pairs(items: Sequence[Signal]) -> List[Pair]:
    """Index pairs worth asking the judge about. No network."""
    pairs: List[Pair] = []
    for i in range(len(items)):
        for j in range(i + 1, len(items)):
            a, b = items[i], items[j]
            if a.type == HIRING and b.type == HIRING:
                if _same_url(a, b):
                    pairs.append((i, j))
                continue  # two different openings are two happenings
            if _same_url(a, b) or _job_title_inside(a, b) or _job_title_inside(b, a):
                pairs.append((i, j))
            elif overlap(a.summary, b.summary) >= PAIR_FLOOR:
                pairs.append((i, j))
    return pairs


class DuplicateJudge(Protocol):
    """Returns the subset of `pairs` that describe the same real-world happening."""

    def same_happening(self, items: Sequence[Signal], pairs: Sequence[Pair],
                       company: str) -> List[Pair]: ...


class RuleJudge:
    """Deterministic stand-in for the production LLM judge.

    Same happening if: same URL; or a job title is quoted in the other item; or the two
    share at least three distinctive words (company name removed) covering 60% of the
    shorter one. Items that each name a number or period, and name different ones
    ("Q1" vs "Q2", "2025" vs "2026"), stay separate however similar the rest is.
    """

    MIN_SHARED = 3  # example values
    MIN_SHARE = 0.6  # example values

    def same_happening(self, items: Sequence[Signal], pairs: Sequence[Pair],
                       company: str) -> List[Pair]:
        noise = tokens(company)
        out: List[Pair] = []
        for i, j in pairs:
            a, b = items[i], items[j]
            if _same_url(a, b) or _job_title_inside(a, b) or _job_title_inside(b, a):
                out.append((i, j))
                continue
            ta, tb = tokens(a.summary) - noise, tokens(b.summary) - noise
            nums_a = {t for t in ta if any(ch.isdigit() for ch in t)}
            nums_b = {t for t in tb if any(ch.isdigit() for ch in t)}
            if nums_a and nums_b and not nums_a & nums_b:
                continue
            shared = ta & tb
            if len(shared) >= self.MIN_SHARED and \
                    len(shared) / max(min(len(ta), len(tb)), 1) >= self.MIN_SHARE:
                out.append((i, j))
        return out


def _loser(items: Sequence[Signal], i: int, j: int) -> int:
    pa, pb = PRECEDENCE.get(items[i].type, 0), PRECEDENCE.get(items[j].type, 0)
    if pa != pb:
        return j if pa > pb else i
    return max(i, j)  # same source type: keep the one listed first


def dedupe(items: Sequence[Signal], judge: DuplicateJudge,
           company: str = "") -> Tuple[List[Signal], List[Tuple[Signal, Signal]]]:
    """Return (kept, dropped) where dropped is [(removed, kept_twin), ...].

    Move signals are about the person, never duplicated by another source, and are
    passed through untouched.
    """
    pool = [s for s in items if s.type in PRECEDENCE]
    others = [s for s in items if s.type not in PRECEDENCE]
    pairs = candidate_pairs(pool)
    if not pairs:
        return list(items), []
    try:
        allowed = set(pairs)
        confirmed = [p for p in judge.same_happening(pool, pairs, company) if p in allowed]
    except Exception:  # noqa: BLE001 - a judge failure must never cost the card
        return list(items), []
    drops = {}
    for i, j in confirmed:
        loser = _loser(pool, i, j)
        drops.setdefault(loser, pool[j if loser == i else i])
    kept = others + [s for k, s in enumerate(pool) if k not in drops]
    return kept, [(pool[k], twin) for k, twin in sorted(drops.items())]


def flatten(groups: Iterable[Sequence[Signal]]) -> List[Signal]:
    """Concatenate signal lists in order."""
    return [s for g in groups for s in g]
