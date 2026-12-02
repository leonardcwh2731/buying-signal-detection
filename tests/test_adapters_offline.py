"""Pure helpers of the real adapters. No network: nothing here calls a vendor."""

from __future__ import annotations

from buying_signals.adapters.apify_google_news import rss_url
from buying_signals.adapters.claude import judge_from_env
from buying_signals.adapters.rapidapi_linkedin import username_from_url
from buying_signals.adapters.site_fetcher import parse
from buying_signals.dedup import RuleJudge


def test_profile_slug_and_news_query():
    assert username_from_url("https://www.linkedin.com/in/jane-doe-123/?x=1") == "jane-doe-123"
    assert "when%3A7d" in rss_url("Acme Studio")


def test_static_parse_drops_scripts_and_reads_listing_headings():
    html = ("<html><script>var x=1</script><h2>Arc launch film</h2><p>Body copy</p>"
            "<h3>Winter catalog</h3></html>")
    snap = parse(html, "https://acme.example.com/work", "case_studies")
    assert "var x" not in snap.text
    assert sorted(snap.items.values()) == ["Arc launch film", "Winter catalog"]


def test_mock_judge_is_default_without_key(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    assert isinstance(judge_from_env(), RuleJudge)
