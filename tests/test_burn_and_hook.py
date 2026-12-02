from __future__ import annotations

from datetime import timedelta

from conftest import make_contact, make_signal

from buying_signals.burn import BurnLedger, drop_burned
from buying_signals.hook import best_hook, score
from buying_signals.models import COMPANY_NEWS, HIRING, JOB_CHANGE, LINKEDIN_POST


def test_signal_key_survives_redetection(today):
    a = make_signal(COMPANY_NEWS, "Acme launches Arc", event_date=today)
    b = make_signal(COMPANY_NEWS, "Acme launches Arc", event_date=today)
    b.detected_on = today + timedelta(days=3)
    assert a.key() == b.key()


def test_burned_signal_is_never_offered_again(today):
    ledger = BurnLedger()
    c = make_contact()
    move = make_signal(JOB_CHANGE, "Joined Beta", event_date=today - timedelta(days=5))
    post = make_signal(LINKEDIN_POST, "My post", event_date=today - timedelta(days=1))
    assert best_hook(c, [move, post], set(), today).signal is move
    ledger.record_send(c.contact_id, move, today)
    burned = ledger.burned_keys([c.contact_id])[c.contact_id]
    assert best_hook(c, [move, post], burned, today).signal is post
    ledger.record_send(c.contact_id, post, today)
    burned = ledger.burned_keys([c.contact_id])[c.contact_id]
    hook = best_hook(c, [move, post], burned, today)
    assert hook.signal is None and "already used" in hook.reason


def test_burn_is_per_contact_and_idempotent(today):
    ledger = BurnLedger()
    sig = make_signal(COMPANY_NEWS, "Acme launches Arc")
    ledger.record_send("a", sig, today)
    ledger.record_send("a", sig, today)
    assert ledger.count() == 1
    assert ledger.burned_keys(["a", "b"]) == {"a": {sig.key()}}


def test_unreadable_ledger_fails_open(today):
    ledger = BurnLedger()
    ledger._db.close()
    assert ledger.burned_keys(["a"]) == {}
    assert drop_burned([make_signal(JOB_CHANGE, "x")], set())


def test_unfit_signal_cannot_win_even_if_freshest(today):
    c = make_contact(job_title="VP Marketing")
    eng = make_signal(HIRING, "Hiring: Engineer", department="engineering", event_date=today)
    old_news = make_signal(COMPANY_NEWS, "Acme campaign", event_type="New Product Launch",
                           event_date=today - timedelta(days=6))
    assert best_hook(c, [eng, old_news], set(), today).signal is old_news


def test_score_decays_with_event_age(today):
    fresh = make_signal(LINKEDIN_POST, "p", event_date=today)
    old = make_signal(LINKEDIN_POST, "p", event_date=today - timedelta(days=20))
    assert score(fresh, today) > score(old, today)
