"""External data behind small interfaces, plus a fixture-backed mock.

Production reads LinkedIn profiles and posts, a news feed and a jobs endpoint (it also
read the company website until that step was retired on 2026-09-28). Here every one of
those is a method on `SignalSources`, and `FixtureSources` answers from the JSON files in
data/sample/. It also counts calls, so the demo can show that company-level lookups happen
once per company, not once per contact.
"""

from __future__ import annotations

import json
from collections import Counter
from datetime import date
from pathlib import Path
from typing import Dict, List, Optional, Protocol, Tuple

from .models import Contact, Position, Signal
from .site_changes import Snapshot


class SignalSources(Protocol):
    """Everything the refresh needs from the outside world."""

    def positions(self, contact: Contact) -> List[Position]: ...

    def posts(self, contact: Contact) -> List[Dict]: ...

    def news(self, company: str, domain: str) -> List[Dict]: ...

    def jobs(self, domain: str) -> List[Dict]: ...

    def site_pages(self, domain: str) -> List[Tuple[Optional[Snapshot], Snapshot]]: ...


def _day(raw: Optional[str]) -> Optional[date]:
    return date.fromisoformat(raw) if raw else None


def _snapshot(raw: Optional[Dict]) -> Optional[Snapshot]:
    if not raw:
        return None
    return Snapshot(url=raw["url"], kind=raw["kind"], text=raw.get("text", ""),
                    items=raw.get("items", {}), people=raw.get("people", {}))


def load_contacts(sample_dir: Path) -> List[Contact]:
    """Read contacts.json into Contact objects, including any stored signals."""
    raw = json.loads((sample_dir / "contacts.json").read_text())
    contacts = []
    for c in raw:
        stored = [
            Signal(type=s["type"], summary=s["summary"], event_date=_day(s.get("event_date")),
                   detected_on=date.fromisoformat(s["detected_on"]), source=s["source"],
                   url=s.get("url", ""), event_type=s.get("event_type", ""))
            for s in c.get("stored_signals", [])
        ]
        contacts.append(Contact(
            contact_id=c["contact_id"], full_name=c["full_name"], job_title=c["job_title"],
            company=c["company"], company_domain=c["company_domain"], tier=c["tier"],
            rank=c.get("rank"), country=c.get("country", "US"),
            is_buyer=c.get("is_buyer", True), stored_signals=stored,
        ))
    return contacts


class FixtureSources:
    """Mock adapter: answers every lookup from data/sample/*.json."""

    def __init__(self, sample_dir: Path) -> None:
        def read(name: str):
            return json.loads((sample_dir / name).read_text())

        self._profiles = read("profiles.json")
        self._posts = read("posts.json")
        self._news = read("news.json")
        self._jobs = read("jobs.json")
        self._sites = read("site_snapshots.json")
        self.calls: Counter = Counter()
        self._baselined: set = set()

    def positions(self, contact: Contact) -> List[Position]:
        self.calls["profile"] += 1
        return [Position(p["title"], p["company"], _day(p.get("start")), _day(p.get("end")))
                for p in self._profiles.get(contact.contact_id, [])]

    def posts(self, contact: Contact) -> List[Dict]:
        self.calls["posts"] += 1
        return self._posts.get(contact.contact_id, [])

    def news(self, company: str, domain: str) -> List[Dict]:
        self.calls["news"] += 1
        return self._news.get(domain, [])

    def jobs(self, domain: str) -> List[Dict]:
        self.calls["jobs"] += 1
        return self._jobs.get(domain, [])

    def site_pages(self, domain: str) -> List[Tuple[Optional[Snapshot], Snapshot]]:
        """First call: (stored snapshot, today's fetch). Later calls: the baseline has
        moved to today's fetch and the page has not changed again."""
        self.calls["site"] += 1
        pages = self._sites.get(domain, [])
        if domain in self._baselined:
            return [(_snapshot(p["current"]), _snapshot(p["current"])) for p in pages]
        self._baselined.add(domain)
        return [(_snapshot(p.get("previous")), _snapshot(p["current"])) for p in pages]
