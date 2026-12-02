"""LinkedIn profile, posts and company jobs via RapidAPI's Professional Network Data API.

Production runs 20 worker threads against one account limit of 300 requests per minute,
so every call goes through one shared token bucket. Billed per call, hit or miss.
Env: RAPIDAPI_KEY.
"""

from __future__ import annotations

import os
from datetime import date
from typing import Dict, List, Optional

from ..models import Position
from .http import TokenBucket, get_json, post_json

HOST = "professional-network-data.p.rapidapi.com"
RATE_PER_MINUTE = 300  # production value: the account limit
WORKERS = 20  # production value: refresh threads sharing the limiter
TIMEOUT_S = 8  # production value

limiter = TokenBucket(RATE_PER_MINUTE, 60.0)


def _headers() -> Dict[str, str]:
    return {"x-rapidapi-key": os.environ["RAPIDAPI_KEY"], "x-rapidapi-host": HOST}


def username_from_url(url: str) -> str:
    """Profile slug from a profile URL."""
    part = url.rstrip("/").split("/in/")[-1]
    return part.split("?")[0].split("/")[0]


def _ymd(raw: Optional[Dict]) -> Optional[date]:
    if not raw or not raw.get("year"):
        return None
    return date(int(raw["year"]), int(raw.get("month") or 1), 1)


class RapidApiLinkedIn:
    """Profile positions, recent posts and company job postings."""

    def positions(self, profile_url: str) -> List[Position]:
        """Current and past roles. A role whose end year is 0 or missing is current."""
        limiter.acquire()
        body = get_json(f"https://{HOST}/data-connection-count",
                        {"username": username_from_url(profile_url)}, _headers(), TIMEOUT_S)
        data = (body or {}).get("data") or {}
        out = []
        for p in data.get("position") or []:
            end = p.get("end") or {}
            out.append(Position(
                title=(p.get("title") or "").strip(),
                company=(p.get("companyName") or "").strip(),
                start=_ymd(p.get("start")),
                end=_ymd(end) if end.get("year") else None,
            ))
        return out

    def posts(self, profile_url: str) -> List[Dict]:
        """Recent posts in the shape `posts_news.post_signals` reads."""
        limiter.acquire()
        body = get_json(f"https://{HOST}/get-profile-posts",
                        {"username": username_from_url(profile_url), "start": "0"},
                        _headers(), TIMEOUT_S)
        return [{
            "text": p.get("text") or "",
            "posted_on": (p.get("postedDate") or "")[:10],
            "url": p.get("postUrl") or p.get("url") or "",
            "is_repost": bool(p.get("isRepost") or p.get("reposted")),
        } for p in (body or {}).get("data") or []]

    def company_jobs(self, company_id: int) -> List[Dict]:
        """Open postings for one company, newest first."""
        limiter.acquire()
        body = post_json(f"https://{HOST}/company-jobs",
                         {"companyIds": [company_id], "sort": "mostRecent", "page": 1},
                         _headers(), TIMEOUT_S)
        items = ((body or {}).get("data") or {}).get("items") or []
        return [{
            "title": j.get("title") or "",
            "posted_on": (j.get("postAt") or "")[:10],
            "location": j.get("location") or "",
            "country": j.get("country") or "",
            "url": j.get("url") or "",
        } for j in items]
