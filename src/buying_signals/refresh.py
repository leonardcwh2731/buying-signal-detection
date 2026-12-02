"""The daily refresh: take the top of the ranked pool and rebuild every contact's signals.

The window IS the throttle. Whatever was selected gets refreshed, every day. There is no
per-contact "checked recently, skip it" gate: in production such a gate silently shrank a
100-contact window to as few as 19, which starved the next step of fresh hooks. So the
only exclusion is Tier E (never contact), and a runtime assertion fails loudly if any
selected contact would be skipped.

Per contact:
  1. job moves from the profile, then prune stored move signals that are provably stale
  2. recent original posts
  3. company news, hiring and website changes, each fetched ONCE per company per run
  4. merge with stored signals, de-duplicate across sources
  5. drop burned and unfit signals, then pick the best hook
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import Dict, List, Optional, Sequence, Tuple

from .burn import BurnLedger
from .dedup import DuplicateJudge, RuleJudge, dedupe
from .hiring import hiring_signals
from .hook import best_hook, rank_signals
from .job_moves import detect_job_moves, prune_stale_job_signals
from .models import HIRING, Contact, Hook, Signal
from .posts_news import KeywordNewsClassifier, NewsClassifier, news_signals, post_signals
from .site_changes import RuleSiteClassifier, SiteChangeClassifier, diff_snapshots, site_signals
from .sources import SignalSources

DAILY_WINDOW = 100  # production value: daily window; weekly runs cover the whole pool
REACHABLE_TIERS = ("A", "B", "C")


def should_refresh(contact: Contact) -> bool:
    """Every selected contact is refreshed, except Tier E. No age-based cadence."""
    return contact.tier != "E"


def select_window(contacts: Sequence[Contact], size: int = DAILY_WINDOW) -> List[Contact]:
    """Top `size` reachable contacts: buyers first by rank, connectors top up the rest.

    Buyers-first is an ORDER, not an exclusion: a thin roster still fills the window with
    its best connectors instead of refreshing fewer contacts.
    """
    pool = [c for c in contacts if c.tier in REACHABLE_TIERS and c.rank is not None]
    return sorted(pool, key=lambda c: (not c.is_buyer, c.rank))[:size]


@dataclass
class ContactResult:
    """Everything the refresh learned about one contact, for the report."""

    contact: Contact
    signals: List[Signal]
    new_signals: List[Signal]
    pruned: List[Signal]
    duplicates: List[Tuple[Signal, Signal]]
    unfit: List[Signal]
    burned: List[Signal]
    hook: Hook


@dataclass
class RefreshReport:
    """Outcome of one daily refresh run."""

    window_size: int
    results: List[ContactResult] = field(default_factory=list)
    company_lookups: Dict[str, int] = field(default_factory=dict)
    site_log: List[Tuple[str, str, str]] = field(default_factory=list)  # (url, outcome, why)


@dataclass
class _CompanyCache:
    news: Dict[str, List[Signal]] = field(default_factory=dict)
    jobs: Dict[str, List[Dict]] = field(default_factory=dict)
    site: Dict[str, List[Signal]] = field(default_factory=dict)
    site_log: List[Tuple[str, str, str]] = field(default_factory=list)


def _merge(stored: Sequence[Signal], fresh: Sequence[Signal]) -> List[Signal]:
    """Union by signal key; a fresh copy replaces a stored one with the same key.

    Job postings are perishable state: a filled role disappears from the source. Stored
    postings are therefore replaced wholesale by today's fetch, even when it is empty,
    so a closed role never keeps saying "they're hiring".
    """
    by_key = {s.key(): s for s in stored if s.type != HIRING}
    by_key.update({s.key(): s for s in fresh})
    return list(by_key.values())


def refresh_contact(
    contact: Contact,
    sources: SignalSources,
    today: date,
    cache: _CompanyCache,
    burned: set,
    news_classifier: NewsClassifier,
    site_classifier: SiteChangeClassifier,
    judge: DuplicateJudge,
) -> ContactResult:
    """Refresh one contact's signals and choose a hook."""
    positions = sources.positions(contact)
    fresh: List[Signal] = detect_job_moves(contact, positions, today)
    fresh += post_signals(sources.posts(contact), today)

    domain = contact.company_domain
    if domain not in cache.news:
        cache.news[domain] = news_signals(
            sources.news(contact.company, domain), contact.company, news_classifier, today)
    if domain not in cache.jobs:
        cache.jobs[domain] = sources.jobs(domain)
    if domain not in cache.site:
        cache.site[domain] = []
        for prev, curr in sources.site_pages(domain):
            verdict = diff_snapshots(prev, curr)
            found = site_signals(prev, curr, site_classifier, today)
            outcome = ("redesign, ignored" if verdict.redesign else
                       f"{len(found)} signal(s)" if found else "no signal")
            cache.site_log.append((curr.url, outcome, verdict.reason))
            cache.site[domain].extend(found)
    fresh += cache.news[domain]
    fresh += hiring_signals(cache.jobs[domain], contact, today)
    fresh += cache.site[domain]

    merged = _merge(contact.stored_signals, fresh)
    kept = prune_stale_job_signals(merged, positions, today)
    pruned = [s for s in merged if s not in kept]
    kept, duplicates = dedupe(kept, judge, contact.company)

    stored_keys = {s.key() for s in contact.stored_signals}
    new = [s for s in kept if s.key() not in stored_keys]
    _ranked, burned_out, unfit = rank_signals(contact, kept, burned, today)
    hook = best_hook(contact, kept, burned, today)
    return ContactResult(contact, kept, new, pruned, duplicates, unfit, burned_out, hook)


def run_refresh(
    contacts: Sequence[Contact],
    sources: SignalSources,
    ledger: BurnLedger,
    today: date,
    window: int = DAILY_WINDOW,
    news_classifier: Optional[NewsClassifier] = None,
    site_classifier: Optional[SiteChangeClassifier] = None,
    judge: Optional[DuplicateJudge] = None,
) -> RefreshReport:
    """Refresh the top `window` contacts and return a report with one hook each."""
    selected = select_window(contacts, window)
    throttled = [c.contact_id for c in selected if not should_refresh(c)]
    assert not throttled, f"window shrank: {len(throttled)} selected contacts would be skipped"

    cache = _CompanyCache()
    burned = ledger.burned_keys(c.contact_id for c in selected)
    report = RefreshReport(window_size=len(selected))
    for contact in selected:
        report.results.append(refresh_contact(
            contact, sources, today, cache, burned.get(contact.contact_id, set()),
            news_classifier or KeywordNewsClassifier(),
            site_classifier or RuleSiteClassifier(),
            judge or RuleJudge(),
        ))
    assert len(report.results) == len(selected), "every selected contact must be refreshed"
    report.company_lookups = {"companies": len(cache.news), "contacts": len(selected)}
    report.site_log = list(cache.site_log)
    return report


def persist(report: RefreshReport) -> None:
    """Write refreshed signals back onto each contact (the demo's 'database')."""
    for r in report.results:
        r.contact.stored_signals = list(r.signals)
