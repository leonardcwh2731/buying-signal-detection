from __future__ import annotations

from pathlib import Path

import pytest
from conftest import make_contact

from buying_signals import refresh
from buying_signals.burn import BurnLedger
from buying_signals.refresh import run_refresh, select_window
from buying_signals.sources import FixtureSources, load_contacts

SAMPLE = Path(__file__).resolve().parent.parent / "data" / "sample"


def test_window_is_top_n_reachable_by_rank():
    cs = [make_contact(contact_id=f"c{i}", rank=i) for i in range(1, 6)]
    cs += [make_contact(contact_id="d", tier="D", rank=None),
           make_contact(contact_id="e", tier="E", rank=None)]
    assert [c.contact_id for c in select_window(cs, 3)] == ["c1", "c2", "c3"]


def test_window_never_shrinks_from_an_age_gate(monkeypatch, today):
    contacts = load_contacts(SAMPLE)
    report = run_refresh(contacts, FixtureSources(SAMPLE), BurnLedger(), today, window=10)
    assert report.window_size == 10 and len(report.results) == 10

    # A reintroduced "checked recently, skip" gate must fail loudly, not shrink silently.
    monkeypatch.setattr(refresh, "should_refresh", lambda c: c.rank % 2 == 0)
    with pytest.raises(AssertionError, match="window shrank"):
        run_refresh(contacts, FixtureSources(SAMPLE), BurnLedger(), today, window=10)


def test_company_lookups_happen_once_per_company(today):
    sources = FixtureSources(SAMPLE)
    report = run_refresh(load_contacts(SAMPLE), sources, BurnLedger(), today, window=10)
    companies = {r.contact.company_domain for r in report.results}
    assert sources.calls["news"] == len(companies) < report.window_size


def test_end_to_end_rules_fire_on_fixtures(today):
    report = run_refresh(load_contacts(SAMPLE), FixtureSources(SAMPLE), BurnLedger(), today,
                         window=10)
    assert sum(len(r.pruned) for r in report.results) >= 2
    assert sum(len(r.duplicates) for r in report.results) >= 2
    assert sum(len(r.unfit) for r in report.results) >= 3
    assert all(r.hook.reason for r in report.results)


def test_closed_job_posting_is_not_carried_forward(today):
    from conftest import make_signal

    from buying_signals.refresh import _merge

    old_post = make_signal("hiring", "Hiring: Brand Designer", url="closed")
    news = make_signal("company_news", "Acme launches")
    assert _merge([old_post, news], []) == [news]


def test_buyers_fill_the_window_first_and_connectors_top_up():
    cs = [make_contact(contact_id="conn1", rank=1, is_buyer=False),
          make_contact(contact_id="buy5", rank=5),
          make_contact(contact_id="buy9", rank=9),
          make_contact(contact_id="conn2", rank=2, is_buyer=False)]
    assert [c.contact_id for c in select_window(cs, 3)] == ["buy5", "buy9", "conn1"]
