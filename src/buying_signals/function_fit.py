"""Function fit: is this signal a believable hook for someone in THIS job?

A CFO does not care that the company hired a designer; a marketing VP has nothing to say
about a new engineering req. The test is relevance to the person's role, not whether the
news is good or bad.

Rule shape: fail OPEN on unknowns, CLOSED on proven mismatches. An unrecognised title or
an untyped event passes, because the mapping is not exhaustive and silently dropping every
unmapped signal would empty the pool. What gets rejected is a known lane paired with an
event that lane has no reason to talk about. Signals about the person themselves (job
moves, their own posts) always fit.
"""

from __future__ import annotations

import re
from typing import Dict, FrozenSet

from .models import COMPANY_NEWS, HIRING, SITE_CHANGE, Signal

# Contact title -> function lane. First match wins, most specific first. # example values
_TITLE_LANES = (
    ("finance", ("cfo", "chief financial", "finance", "controller", "treasurer")),
    ("people", ("talent", "recruit", "people", "human resources", " hr ")),
    ("engineering", ("cto", "engineer", "technology", "developer", "it director")),
    ("creative", ("creative director", "art director", "designer", "copywriter", "creative")),
    ("marketing", ("cmo", "marketing", "brand", "growth", "content", "communications")),
    ("sales", ("cro", "sales", "revenue", "business development", "partnerships")),
    ("operations", ("coo", "operations", "supply chain", "logistics")),
    ("executive", ("ceo", "founder", "president", "managing director", "general manager")),
)

# Lane -> news event types it can credibly open on. # example values
_NEWS_FIT: Dict[str, FrozenSet[str]] = {
    "finance": frozenset({"Financial Result", "Merger & Acquisition", "Business Expansion"}),
    "people": frozenset({"Executive Appointment", "Business Expansion"}),
    "engineering": frozenset({"New Product Launch", "Alliance & Partnership"}),
    "creative": frozenset({"Advertisement/Branding/Campaign", "Awards & Recognition",
                           "New Product Launch"}),
    "marketing": frozenset({"New Product Launch", "Advertisement/Branding/Campaign",
                            "Awards & Recognition", "Alliance & Partnership"}),
    "sales": frozenset({"Merger & Acquisition", "Business Expansion", "Financial Result",
                        "Alliance & Partnership"}),
    "operations": frozenset({"Business Expansion", "Merger & Acquisition"}),
}

# Lane -> hiring departments it can credibly talk about. # example values
_HIRING_FIT: Dict[str, FrozenSet[str]] = {
    "finance": frozenset({"finance"}),
    "people": frozenset({"people", "engineering", "marketing", "sales", "creative",
                         "finance", "operations"}),
    "engineering": frozenset({"engineering"}),
    "creative": frozenset({"creative", "marketing"}),
    "marketing": frozenset({"marketing", "creative"}),
    "sales": frozenset({"sales", "marketing"}),
    "operations": frozenset({"operations"}),
}


# Lane -> website change labels it can credibly talk about. # example values
_SITE_FIT: Dict[str, FrozenSet[str]] = {
    "finance": frozenset(),
    "people": frozenset({"new_hire", "team_promotion"}),
    "engineering": frozenset({"new_service"}),
    "creative": frozenset({"new_work", "messaging_change", "new_hire", "team_promotion"}),
    "marketing": frozenset({"new_work", "new_service", "messaging_change"}),
    "sales": frozenset({"new_work", "new_service"}),
    "operations": frozenset({"new_service"}),
}

_FIT_TABLES = {COMPANY_NEWS: _NEWS_FIT, HIRING: _HIRING_FIT, SITE_CHANGE: _SITE_FIT}


def function_lane(job_title: str) -> str:
    """The contact's function lane, or "" if the title does not say."""
    text = " ".join(re.findall(r"[a-z0-9&]+", (job_title or "").lower()))
    padded = f" {text} "
    for lane, needles in _TITLE_LANES:
        # Whole-word match: "cto" must not fire inside "director".
        if any(f" {n.strip()} " in padded for n in needles):
            return lane
    return ""


def fits(signal: Signal, job_title: str) -> bool:
    """True when `signal` is a legitimate hook for someone with `job_title`.

    Executives (CEO, founder) take any company-level signal: the whole company is
    their job. News is judged by event type, hiring by the role's department, website
    changes by their label.
    """
    table = _FIT_TABLES.get(signal.type)
    if table is None:
        return True  # about the person themselves
    lane = function_lane(job_title)
    if not lane or lane == "executive" or lane not in table:
        return True
    label = signal.department if signal.type == HIRING else signal.event_type
    if not label:
        return True  # untyped: cannot prove a mismatch
    return label in table[lane]


def fit_reason(signal: Signal, job_title: str) -> str:
    """Short human explanation of a rejection, for the audit log."""
    lane = function_lane(job_title) or "unknown"
    label = signal.department if signal.type == HIRING else signal.event_type
    article = "an" if label[:1] in "aeiou" else "a"
    what = {HIRING: f"{article} {label} job opening", COMPANY_NEWS: f"{label} news",
            SITE_CHANGE: f"a website change ({label})"}.get(signal.type, signal.type)
    return f"{what} is not a hook for a {lane} role"


