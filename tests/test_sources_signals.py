from __future__ import annotations

from datetime import timedelta

from conftest import make_contact

from buying_signals.hiring import department_of, hiring_signals, title_relevance
from buying_signals.posts_news import KeywordNewsClassifier, news_signals, post_signals


def test_posts_skip_reposts_and_old_posts(today):
    posts = [
        {"text": "Fresh take", "posted_on": str(today - timedelta(days=2))},
        {"text": "Shared", "posted_on": str(today), "is_repost": True},
        {"text": "Old one", "posted_on": str(today - timedelta(days=90))},
    ]
    assert [s.summary for s in post_signals(posts, today)] == ["Fresh take"]


def test_news_dedupes_identical_titles_and_drops_off_topic(today):
    d = str(today - timedelta(days=1))
    arts = [
        {"title": "Acme Studio launches a new line", "published_on": d},
        {"title": "Acme Studio launches a new line!", "published_on": d},
        {"title": "Ten trends to watch", "published_on": d},
        {"title": "Acme Studio launches old thing", "published_on": str(today.replace(year=2024))},
    ]
    sigs = news_signals(arts, "Acme Studio", KeywordNewsClassifier(), today)
    assert len(sigs) == 1 and sigs[0].event_type == "New Product Launch"


def test_hiring_floor_and_country_gate(today):
    c = make_contact(job_title="Brand Manager", country="US")
    jobs = [
        {"title": "Brand Designer", "posted_on": str(today - timedelta(days=5)),
         "country": "US", "url": "u1"},
        {"title": "Brand Lead", "posted_on": str(today - timedelta(days=80)),
         "country": "US", "url": "u2"},
        {"title": "Brand Lead", "posted_on": str(today - timedelta(days=5)),
         "country": "PH", "url": "u3"},
        {"title": "Brand Lead", "country": "US", "url": "u4"},
    ]
    assert [s.url for s in hiring_signals(jobs, c, today)] == ["u1"]


def test_employer_name_never_counts_as_title_match():
    assert title_relevance("Acme Studio Data Analyst", "Acme Studio Producer", "Acme Studio") == 0
    assert title_relevance("Senior Producer", "Producer", "Acme Studio") > 0


def test_department_of():
    assert department_of("Senior Software Engineer") == "engineering"
    assert department_of("Brand Designer") == "marketing"
    assert department_of("Mystery Role") == ""
