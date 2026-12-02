from __future__ import annotations

from conftest import make_signal

from buying_signals.dedup import RuleJudge, candidate_pairs, dedupe
from buying_signals.models import COMPANY_NEWS, HIRING, JOB_CHANGE, LINKEDIN_POST, SITE_CHANGE


def test_same_launch_from_two_outlets_collapses_to_one():
    a = make_signal(COMPANY_NEWS, "Acme Studio launches the Arc trail stove", url="n1")
    b = make_signal(COMPANY_NEWS, "First look: the Arc trail stove from Acme Studio", url="n2")
    kept, dropped = dedupe([a, b], RuleJudge(), "Acme Studio")
    assert kept == [a] and dropped == [(b, a)]  # earlier item wins within one source


def test_similar_but_different_reports_stay_separate():
    a = make_signal(COMPANY_NEWS, "Acme Studio reports Q1 revenue growth")
    b = make_signal(COMPANY_NEWS, "Acme Studio reports Q2 revenue growth")
    kept, dropped = dedupe([a, b], RuleJudge(), "Acme Studio")
    assert len(kept) == 2 and not dropped


def test_job_posting_beats_post_about_the_same_role():
    post = make_signal(LINKEDIN_POST, "We're hiring a Senior Brand Designer, come join us!")
    job = make_signal(HIRING, "Hiring: Senior Brand Designer",
                      extra={"job_title": "Senior Brand Designer"})
    kept, dropped = dedupe([post, job], RuleJudge())
    assert kept == [job] and dropped[0][0] is post


def test_two_different_openings_are_never_paired():
    a = make_signal(HIRING, "Hiring: Brand Designer", url="j1",
                    extra={"job_title": "Brand Designer"})
    b = make_signal(HIRING, "Hiring: Senior Brand Designer", url="j2",
                    extra={"job_title": "Senior Brand Designer"})
    assert candidate_pairs([a, b]) == []


def test_two_changes_on_one_page_are_not_duplicates():
    a = make_signal(SITE_CHANGE, "New on the team: Ann, Animator", url="https://acme.example.com/team")
    b = make_signal(SITE_CHANGE, "Bo moved from Producer to Head of Production",
                    url="https://acme.example.com/team")
    kept, _ = dedupe([a, b], RuleJudge())
    assert len(kept) == 2


class _BadJudge:
    def same_happening(self, items, pairs, company):
        return [(0, 1), (5, 9)]  # (5, 9) was never shortlisted


class _BrokenJudge:
    def same_happening(self, items, pairs, company):
        raise TimeoutError("judge down")


def test_judge_can_only_drop_shortlisted_pairs():
    a = make_signal(COMPANY_NEWS, "Acme Studio launches the Arc trail stove", url="n1")
    b = make_signal(COMPANY_NEWS, "Arc trail stove launches from Acme Studio", url="n2")
    c = make_signal(JOB_CHANGE, "Joined Acme Studio")
    kept, dropped = dedupe([a, b, c], _BadJudge(), "Acme Studio")
    assert len(dropped) == 1 and c in kept


def test_judge_failure_returns_input_unchanged():
    a = make_signal(COMPANY_NEWS, "Acme Studio launches the Arc trail stove", url="n1")
    b = make_signal(COMPANY_NEWS, "Arc trail stove launches from Acme Studio", url="n2")
    kept, dropped = dedupe([a, b], _BrokenJudge(), "Acme Studio")
    assert kept == [a, b] and dropped == []
