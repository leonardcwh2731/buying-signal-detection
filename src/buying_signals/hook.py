"""Pick the single best hook per contact, with a plain-English reason.

Order of operations matters: burned signals and signals that do not fit the person's job
are removed FIRST, then the survivors are scored. Scoring a recycled or irrelevant signal
and hoping it loses is how it ends up winning anyway.
"""

from __future__ import annotations

from datetime import date
from typing import List, Optional, Sequence, Set, Tuple

from .burn import drop_burned
from .function_fit import fits
from .models import (
    COMPANY_NEWS,
    HIRING,
    JOB_CHANGE,
    LINKEDIN_POST,
    NEW_ROLE,
    PROMOTION,
    SITE_CHANGE,
    Contact,
    Hook,
    Signal,
)

# How strong each type is as a reason to write, before ageing. # example values
TYPE_WEIGHT = {
    JOB_CHANGE: 1.00,
    PROMOTION: 0.95,
    NEW_ROLE: 0.80,
    LINKEDIN_POST: 0.70,
    COMPANY_NEWS: 0.60,
    HIRING: 0.50,
    SITE_CHANGE: 0.45,
}

# Days for a signal to lose half its value. Job moves stay usable far longer than a post.
HALF_LIFE_DAYS = {  # example values
    JOB_CHANGE: 60, PROMOTION: 60, NEW_ROLE: 60,
    LINKEDIN_POST: 10, COMPANY_NEWS: 5, HIRING: 20, SITE_CHANGE: 14,
}

_LABEL = {
    JOB_CHANGE: "Job change", PROMOTION: "Promotion", NEW_ROLE: "New role",
    LINKEDIN_POST: "Their post", COMPANY_NEWS: "Company news", HIRING: "Hiring",
    SITE_CHANGE: "Website change",
}


def score(signal: Signal, today: date) -> float:
    """Type weight decayed by age of the underlying event (not the detection date)."""
    when = signal.event_date or signal.detected_on
    age = max((today - when).days, 0)
    half_life = HALF_LIFE_DAYS.get(signal.type, 14)
    return round(TYPE_WEIGHT.get(signal.type, 0.3) * 0.5 ** (age / half_life), 3)


def reason(signal: Signal, today: date) -> str:
    """One line a person can read: what happened, when, and why it is usable."""
    when = signal.event_date or signal.detected_on
    age = (today - when).days
    ago = "today" if age == 0 else f"{age}d ago"
    label = _LABEL.get(signal.type, signal.type)
    if signal.event_type and signal.type in (COMPANY_NEWS, SITE_CHANGE):
        label = f"{label} ({signal.event_type})"
    return f"{label}, {ago}: {signal.summary}"


def rank_signals(
    contact: Contact, signals: Sequence[Signal], burned: Set[str], today: date
) -> Tuple[List[Tuple[float, Signal]], List[Signal], List[Signal]]:
    """Return (ranked, burned_out, unfit) for one contact."""
    usable = drop_burned(signals, burned)
    burned_out = [s for s in signals if s not in usable]
    unfit = [s for s in usable if not fits(s, contact.job_title)]
    fitting = [s for s in usable if fits(s, contact.job_title)]
    ranked = sorted(((score(s, today), s) for s in fitting), key=lambda p: p[0], reverse=True)
    return ranked, burned_out, unfit


def best_hook(
    contact: Contact, signals: Sequence[Signal], burned: Set[str], today: date
) -> Hook:
    """The top-scoring usable signal, or a no-hook result that says why.

    No hook is a valid answer: the email then leans on shared history instead of news.
    """
    ranked, burned_out, _unfit = rank_signals(contact, signals, burned, today)
    if ranked:
        top_score, top = ranked[0]
        return Hook(contact.contact_id, top, top_score, reason(top, today))
    why = "no fresh signal"
    if burned_out:
        why = f"no fresh signal ({len(burned_out)} already used in a sent email)"
    return Hook(contact.contact_id, None, 0.0, why + "; lean on shared history")


def best_of(hooks: Sequence[Hook]) -> Optional[Hook]:
    """Highest-scoring hook in a batch, or None."""
    real = [h for h in hooks if h.signal is not None]
    return max(real, key=lambda h: h.score) if real else None
