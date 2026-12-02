"""Core data types: contacts, positions and typed signals."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import Any, Dict, List, Optional

# Signal types. Job moves are about the person; the rest are about their company or voice.
JOB_CHANGE = "job_change"
PROMOTION = "promotion"
NEW_ROLE = "new_role"
LINKEDIN_POST = "linkedin_post"
COMPANY_NEWS = "company_news"
HIRING = "hiring"
SITE_CHANGE = "site_change"

JOB_MOVE_TYPES = frozenset({JOB_CHANGE, PROMOTION, NEW_ROLE})
ALL_TYPES = (JOB_CHANGE, PROMOTION, NEW_ROLE, LINKEDIN_POST, COMPANY_NEWS, HIRING, SITE_CHANGE)


@dataclass
class Position:
    """One role on a profile. `end` is None while the role is current."""

    title: str
    company: str
    start: Optional[date]
    end: Optional[date] = None

    @property
    def is_current(self) -> bool:
        return self.end is None


@dataclass
class Contact:
    """A dormant contact as stored before today's refresh."""

    contact_id: str
    full_name: str
    job_title: str
    company: str
    company_domain: str
    tier: str  # A/B/C reachable, D unreachable, E never contact
    rank: Optional[int]  # continuous rank across the reachable pool; None for D/E
    country: str = "US"
    is_buyer: bool = True  # client/prospect; False for connectors (peers, partners, vendors)
    stored_signals: List["Signal"] = field(default_factory=list)


@dataclass
class Signal:
    """A typed, dated reason to reach out.

    `event_date` is when the thing happened (role start, post date, article date).
    `detected_on` is when we saw it. Recency rules always read `event_date`.
    """

    type: str
    summary: str
    event_date: Optional[date]
    detected_on: date
    source: str
    url: str = ""
    event_type: str = ""  # news/site sub-label, e.g. "New Product Launch"
    department: str = ""  # hiring signals: the department of the open role
    extra: Dict[str, Any] = field(default_factory=dict)

    def key(self) -> str:
        """Stable identity that survives a re-detection of the same signal.

        Built from type, event date and the start of the summary, never a list index:
        the signal list is rebuilt on every refresh, so an index would point at a
        different signal tomorrow.
        """
        day = self.event_date.isoformat() if self.event_date else ""
        return f"{self.type}|{day}|{self.summary.strip()[:60]}"


@dataclass
class Hook:
    """The single best reason to reach out to one contact today."""

    contact_id: str
    signal: Optional[Signal]
    score: float
    reason: str
