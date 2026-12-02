"""LinkedIn post and company news signals.

Posts: the contact's own recent original posts (reposts are someone else's voice).
News: recent articles about the contact's company, typed by an event classifier and
de-duplicated by title. News is fetched once per company per run; the refresh owns that
cache, not this module.
"""

from __future__ import annotations

import re
from datetime import date, timedelta
from typing import Dict, List, Optional, Protocol, Sequence

from .models import COMPANY_NEWS, LINKEDIN_POST, Signal

POST_WINDOW_DAYS = 30  # example values
NEWS_WINDOW_DAYS = 7  # production value
MAX_POSTS = 2  # production value: posts shown per contact


def _parse_day(raw: str) -> Optional[date]:
    try:
        return date.fromisoformat((raw or "")[:10])
    except ValueError:
        return None


def post_signals(posts: Sequence[Dict], today: date) -> List[Signal]:
    """Recent original posts, newest first, at most MAX_POSTS."""
    cutoff = today - timedelta(days=POST_WINDOW_DAYS)
    out: List[Signal] = []
    for post in posts:
        if post.get("is_repost"):
            continue
        day = _parse_day(post.get("posted_on", ""))
        text = (post.get("text") or "").strip()
        if not text or day is None or day < cutoff:
            continue
        out.append(
            Signal(
                type=LINKEDIN_POST,
                summary=text[:160],
                event_date=day,
                detected_on=today,
                source="linkedin_posts",
                url=post.get("url", ""),
            )
        )
    out.sort(key=lambda s: s.event_date, reverse=True)
    return out[:MAX_POSTS]


class NewsClassifier(Protocol):
    """Labels a headline with an event type, or returns "" when it is not usable news."""

    def classify(self, headline: str, company: str) -> str: ...


# Keyword stand-in for the production LLM classifier. # example values
_EVENT_KEYWORDS = (
    ("New Product Launch", ("launch", "unveil", "introduces", "debuts")),
    ("Executive Appointment", ("appoints", "names", "hires", "new chief")),
    ("Merger & Acquisition", ("acquire", "acquisition", "merger")),
    ("Financial Result", ("revenue", "earnings", "quarter results", "funding")),
    ("Awards & Recognition", ("award", "wins", "named best")),
    ("Advertisement/Branding/Campaign", ("campaign", "rebrand", "ad ")),
    ("Alliance & Partnership", ("partner", "partnership", "teams up")),
    ("Business Expansion", ("opens", "expands", "new office")),
)


class KeywordNewsClassifier:
    """Deterministic classifier used by the demo and tests."""

    def classify(self, headline: str, company: str) -> str:
        text = f" {headline.lower()} "
        if company.lower() not in text:
            return ""  # article is not about this company
        for label, words in _EVENT_KEYWORDS:
            if any(w in text for w in words):
                return label
        return ""


def _title_key(title: str) -> str:
    return re.sub(r"[^a-z0-9 ]", "", title.lower()).strip()


def news_signals(
    articles: Sequence[Dict], company: str, classifier: NewsClassifier, today: date
) -> List[Signal]:
    """Recent, classified, title-deduplicated news signals for one company."""
    cutoff = today - timedelta(days=NEWS_WINDOW_DAYS)
    seen: set = set()
    out: List[Signal] = []
    for art in articles:
        title = (art.get("title") or "").strip()
        key = _title_key(title)
        if not title or key in seen:
            continue
        seen.add(key)
        day = _parse_day(art.get("published_on", ""))
        if day is None or day < cutoff:
            continue
        event = classifier.classify(title, company)
        if not event:
            continue
        out.append(
            Signal(
                type=COMPANY_NEWS,
                summary=title,
                event_date=day,
                detected_on=today,
                source=art.get("outlet", "news"),
                url=art.get("url", ""),
                event_type=event,
            )
        )
    return out
