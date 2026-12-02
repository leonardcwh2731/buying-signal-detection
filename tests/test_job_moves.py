from __future__ import annotations

from datetime import timedelta

from conftest import make_contact, make_signal

from buying_signals.job_moves import detect_job_moves, prune_stale_job_signals
from buying_signals.models import COMPANY_NEWS, JOB_CHANGE, NEW_ROLE, PROMOTION, Position


def _ago(today, days):
    return today - timedelta(days=days)


def test_left_and_joined_elsewhere_is_job_change(today):
    c = make_contact(company="Acme Studio", job_title="Producer")
    pos = [Position("Head of Content", "Beta Works", _ago(today, 20)),
           Position("Producer", "Acme Studio", _ago(today, 900), _ago(today, 25))]
    sigs = detect_job_moves(c, pos, today)
    assert [s.type for s in sigs] == [JOB_CHANGE]
    assert sigs[0].event_date == _ago(today, 20)  # dated by role start, not detection


def test_added_role_while_old_one_current_is_new_role(today):
    c = make_contact(company="Acme Studio")
    pos = [Position("VP Marketing", "Acme Studio", _ago(today, 900)),
           Position("Advisor", "Beta Works", _ago(today, 10))]
    assert [s.type for s in detect_job_moves(c, pos, today)] == [NEW_ROLE]


def test_same_company_new_title_is_promotion(today):
    c = make_contact(company="Acme Studio", job_title="Director of Marketing")
    pos = [Position("VP Marketing", "Acme Studio", _ago(today, 30))]
    assert [s.type for s in detect_job_moves(c, pos, today)] == [PROMOTION]


def test_title_punctuation_alone_is_not_a_promotion(today):
    c = make_contact(company="Acme Studio", job_title="VP, Marketing")
    pos = [Position("VP Marketing", "Acme Studio", _ago(today, 30))]
    assert detect_job_moves(c, pos, today) == []


def test_old_role_produces_no_signal(today):
    c = make_contact(company="Acme Studio", job_title="Producer")
    pos = [Position("Head of Content", "Beta Works", _ago(today, 400))]
    assert detect_job_moves(c, pos, today) == []


def test_prune_drops_dated_stale_move(today):
    old = make_signal(JOB_CHANGE, "Joined Beta", event_date=_ago(today, 400))
    fresh = make_signal(JOB_CHANGE, "Joined Gamma", event_date=_ago(today, 30))
    kept = prune_stale_job_signals([old, fresh], [], today)
    assert kept == [fresh]


def test_prune_undated_move_uses_tenure(today):
    undated = make_signal(PROMOTION, "Promoted", event_date=None)
    old_tenure = [Position("Director", "Acme Studio", _ago(today, 1500))]
    new_tenure = [Position("Director", "Acme Studio", _ago(today, 20))]
    assert prune_stale_job_signals([undated], old_tenure, today) == []
    assert prune_stale_job_signals([undated], new_tenure, today) == [undated]


def test_prune_keeps_undatable_and_non_move_signals(today):
    undated = make_signal(PROMOTION, "Promoted", event_date=None)
    news = make_signal(COMPANY_NEWS, "Acme launches", event_date=_ago(today, 900))
    assert prune_stale_job_signals([undated, news], [], today) == [undated, news]
