"""Company news from a Google News RSS search, fetched through an Apify actor.

The Apify plan allows only a few concurrent runs, so production caps them at 4 with a
semaphore; a 402 means "too many concurrent runs", retried once. Env: APIFY_TOKEN,
APIFY_RSS_ACTOR_ID (an RSS-to-JSON actor).
"""

from __future__ import annotations

import os
import threading
import time
import urllib.error
import urllib.parse
from typing import Dict, List

from .http import post_json

MAX_CONCURRENT_RUNS = 4  # production value
_slots = threading.BoundedSemaphore(MAX_CONCURRENT_RUNS)


def rss_url(company: str, days: int = 7) -> str:
    """Google News RSS search for the company over the last `days` days."""
    q = urllib.parse.quote(f'"{company}" when:{days}d')
    return f"https://news.google.com/rss/search?q={q}&hl=en-US&gl=US&ceid=US:en"


class ApifyGoogleNews:
    """Articles in the shape `posts_news.news_signals` reads."""

    def news(self, company: str, domain: str) -> List[Dict]:
        actor = os.environ["APIFY_RSS_ACTOR_ID"]
        url = (f"https://api.apify.com/v2/acts/{actor}/run-sync-get-dataset-items"
               f"?token={os.environ['APIFY_TOKEN']}")
        for attempt in range(2):
            with _slots:
                try:
                    items = post_json(url, {"url": rss_url(company)}, timeout=120)
                    break
                except urllib.error.HTTPError as err:
                    if err.code != 402 or attempt:
                        raise
            time.sleep(5)
        return [{
            "title": it.get("title") or "",
            "published_on": (it.get("isoDate") or it.get("pubDate") or "")[:10],
            "outlet": it.get("source") or "news",
            "url": it.get("link") or "",
        } for it in items or []]
