from __future__ import annotations

from conftest import make_signal

from buying_signals.function_fit import fits, function_lane
from buying_signals.models import COMPANY_NEWS, HIRING, JOB_CHANGE, LINKEDIN_POST, SITE_CHANGE


def test_lane_uses_whole_words():
    # "cto" sits inside "director"; it must not turn a marketer into an engineer
    assert function_lane("Director of Marketing") == "marketing"
    assert function_lane("CTO") == "engineering"
    assert function_lane("Wizard of Vibes") == ""


def test_engineering_hire_is_not_a_hook_for_marketing_vp():
    eng = make_signal(HIRING, "Hiring: Software Engineer", department="engineering")
    mkt = make_signal(HIRING, "Hiring: Brand Designer", department="marketing")
    assert not fits(eng, "VP Marketing")
    assert fits(mkt, "VP Marketing")


def test_cfo_ignores_design_hire_but_takes_financial_news():
    design = make_signal(HIRING, "Hiring: Designer", department="creative")
    results = make_signal(COMPANY_NEWS, "Q4 results", event_type="Financial Result")
    launch = make_signal(COMPANY_NEWS, "Launch", event_type="New Product Launch")
    assert not fits(design, "Chief Financial Officer")
    assert fits(results, "Chief Financial Officer")
    assert not fits(launch, "CFO")


def test_fails_open_on_unknowns():
    untyped = make_signal(COMPANY_NEWS, "Something happened")
    odd = make_signal(COMPANY_NEWS, "Lawsuit", event_type="Legal")
    assert fits(untyped, "VP Marketing")
    assert fits(odd, "Wizard of Vibes")


def test_person_signals_always_fit_and_ceo_takes_company_signals():
    assert fits(make_signal(JOB_CHANGE, "Joined Beta"), "CFO")
    assert fits(make_signal(LINKEDIN_POST, "My post"), "CFO")
    site = make_signal(SITE_CHANGE, "Added case study", event_type="new_work")
    assert fits(site, "CEO") and not fits(site, "CFO")
