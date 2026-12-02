"""Hiring signals from the contact's company job postings.

A posting qualifies if it is recent and in the contact's country. Postings are ranked by
how close the role is to the contact's own title, and each gets a department so the
function-fit step can reject roles the contact has nothing to do with (an engineering
req is not a hook for a marketing VP). The employer's own name never counts as a title
match: every posting at that company shares it, so it says nothing about relevance.
"""

from __future__ import annotations

import re
from datetime import date, timedelta
from typing import Dict, List, Optional, Sequence

from .models import HIRING, Contact, Signal

POSTING_MAX_AGE_DAYS = 45  # production value
MAX_POSTINGS = 3  # production value

_STOP = {"senior", "junior", "lead", "head", "the", "and", "of", "for", "manager", "director",
         "associate", "assistant", "vice", "president", "vp", "chief", "global", "sr", "jr"}

# Department -> title words. First match wins. # example values
DEPARTMENTS = (
    ("engineering", ("engineer", "developer", "devops", "software", "data scientist", "sre")),
    ("marketing", ("marketing", "brand", "campaign", "growth", "content", "social media")),
    ("creative", ("designer", "creative", "art director", "copywriter", "video")),
    ("sales", ("sales", "account executive", "business development", "partnerships")),
    ("finance", ("finance", "accountant", "controller", "fp&a", "treasury")),
    ("people", ("recruiter", "talent", "people", "hr ")),
    ("operations", ("operations", "logistics", "supply chain", "warehouse")),
)


def department_of(title: str) -> str:
    """Classify a job title into a department, or "" if unknown."""
    text = f" {(title or '').lower()} "
    for dept, words in DEPARTMENTS:
        if any(w in text for w in words):
            return dept
    return ""


def _tokens(text: str) -> set:
    return {t for t in re.split(r"[^a-z0-9]+", (text or "").lower()) if len(t) > 2} - _STOP


def title_relevance(posting_title: str, contact_title: str, company: str = "") -> float:
    """Share of meaningful words two titles have in common, 0..1.

    Generic seniority words and the employer's own name never count.
    """
    a, b = _tokens(posting_title), _tokens(contact_title)
    shared = (a & b) - _tokens(company)
    if not a or not b or not shared:
        return 0.0
    return len(shared) / min(len(a), len(b))


def _posted(job: Dict) -> Optional[date]:
    try:
        return date.fromisoformat((job.get("posted_on") or "")[:10])
    except ValueError:
        return None


def hiring_signals(jobs: Sequence[Dict], contact: Contact, today: date) -> List[Signal]:
    """Rank one company's postings for one contact; return at most MAX_POSTINGS.

    Gates: undated or older than the floor -> drop; other country -> drop. Ranking:
    title relevance, then same department as the contact, then recency.
    """
    floor = today - timedelta(days=POSTING_MAX_AGE_DAYS)
    own_dept = department_of(contact.job_title)
    seen: set = set()
    scored = []
    for job in jobs:
        url, title = job.get("url", ""), (job.get("title") or "").strip()
        posted = _posted(job)
        if not title or not url or url in seen or posted is None or posted < floor:
            continue
        if (job.get("country") or "US") != contact.country:
            continue
        rel = title_relevance(title, contact.job_title, contact.company)
        dept = department_of(title)
        same_dept = 1 if dept and dept == own_dept else 0
        seen.add(url)
        scored.append((rel, same_dept, posted, title, url, dept, job.get("location", "")))
    scored.sort(key=lambda r: (r[0], r[1], r[2]), reverse=True)
    return [
        Signal(
            type=HIRING,
            summary=f"Hiring: {title}" + (f" ({loc})" if loc else ""),
            event_date=posted,
            detected_on=today,
            source="job_postings",
            url=url,
            department=dept,
            extra={"job_title": title},
        )
        for _rel, _same, posted, title, url, dept, loc in scored[:MAX_POSTINGS]
    ]
