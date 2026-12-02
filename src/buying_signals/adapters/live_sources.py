"""`SignalSources` backed by the real tools. Never used by the demo or the tests.

Lookups the contact record does not carry (profile URL, job-postings company id, the
company's key page URLs) are passed in at construction. In production the previous website
snapshot lived in Supabase Postgres (the website step was retired on 2026-09-28); here it
is kept in memory for the life of the object.
"""

from __future__ import annotations

from typing import Dict, List, Optional, Tuple

from ..models import Contact, Position
from ..site_changes import Snapshot
from .apify_google_news import ApifyGoogleNews
from .rapidapi_linkedin import RapidApiLinkedIn
from .site_fetcher import fetch_snapshot


class LiveSources:
    """RapidAPI for profiles, posts and jobs; Apify for news; static/Playwright for sites."""

    def __init__(self, profile_urls: Dict[str, str], company_ids: Dict[str, int],
                 site_pages: Dict[str, List[Tuple[str, str]]]) -> None:
        self._profiles = profile_urls  # contact_id -> profile URL
        self._company_ids = company_ids  # company domain -> job-postings company id
        self._pages = site_pages  # company domain -> [(url, kind)]
        self._linkedin = RapidApiLinkedIn()
        self._news = ApifyGoogleNews()
        self._baseline: Dict[str, Snapshot] = {}

    def positions(self, contact: Contact) -> List[Position]:
        return self._linkedin.positions(self._profiles[contact.contact_id])

    def posts(self, contact: Contact) -> List[Dict]:
        return self._linkedin.posts(self._profiles[contact.contact_id])

    def news(self, company: str, domain: str) -> List[Dict]:
        return self._news.news(company, domain)

    def jobs(self, domain: str) -> List[Dict]:
        cid = self._company_ids.get(domain)
        return self._linkedin.company_jobs(cid) if cid else []

    def site_pages(self, domain: str) -> List[Tuple[Optional[Snapshot], Snapshot]]:
        out = []
        for url, kind in self._pages.get(domain, []):
            curr = fetch_snapshot(url, kind)
            out.append((self._baseline.get(url), curr))
            self._baseline[url] = curr
        return out
