"""Website snapshots: a static fetch first, headless Chromium (Playwright) only for JS shells.

Most agency and brand sites are script shells that return almost no text to a plain GET,
so the static result is checked and escalated. Rendering costs a browser launch per page,
so it is never the first try. Playwright is an optional dependency, imported lazily.
"""

from __future__ import annotations

import re
import urllib.request
from html.parser import HTMLParser
from typing import Dict, List

from ..site_changes import Snapshot

MIN_STATIC_WORDS = 80  # below this the page is treated as a JS shell
USER_AGENT = "Mozilla/5.0 (compatible; signal-refresh/1.0)"


class _TextAndHeadings(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.text: List[str] = []
        self.headings: List[str] = []
        self._skip = 0
        self._in_heading = False

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "noscript"):
            self._skip += 1
        self._in_heading = tag in ("h2", "h3")

    def handle_endtag(self, tag):
        if tag in ("script", "style", "noscript") and self._skip:
            self._skip -= 1
        if tag in ("h2", "h3"):
            self._in_heading = False

    def handle_data(self, data):
        if self._skip or not data.strip():
            return
        self.text.append(data.strip())
        if self._in_heading:
            self.headings.append(data.strip())


def parse(html: str, url: str, kind: str) -> Snapshot:
    """Turn HTML into a Snapshot. Listing pages use h2/h3 headings as their item set."""
    p = _TextAndHeadings()
    p.feed(html)
    items: Dict[str, str] = {re.sub(r"\W+", "-", h.lower()): h for h in p.headings}
    return Snapshot(url=url, kind=kind, text=" ".join(p.text),
                    items=items if kind in ("case_studies", "services") else {})


def fetch_static(url: str) -> str:
    """Plain GET of the page HTML."""
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=15) as resp:
        return resp.read().decode("utf-8", errors="replace")


def render_headless(url: str) -> str:
    """Render the page in headless Chromium and return the final HTML."""
    from playwright.sync_api import sync_playwright

    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        try:
            page = browser.new_page(user_agent=USER_AGENT)
            page.goto(url, wait_until="networkidle", timeout=30000)
            return page.content()
        finally:
            browser.close()


def fetch_snapshot(url: str, kind: str) -> Snapshot:
    """Static first; escalate to Playwright when the static page has too little text."""
    snap = parse(fetch_static(url), url, kind)
    if len(snap.text.split()) >= MIN_STATIC_WORDS:
        return snap
    return parse(render_headless(url), url, kind)
