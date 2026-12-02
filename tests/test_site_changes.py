from __future__ import annotations

from buying_signals.site_changes import RuleSiteClassifier, Snapshot, diff_snapshots, site_signals

BODY = " ".join(f"word{i}" for i in range(200))


def test_first_snapshot_is_baseline():
    v = diff_snapshots(None, Snapshot("u", "about", text=BODY))
    assert not v.significant and "baseline" in v.reason


def test_copyright_tick_is_noise():
    prev = Snapshot("u", "about", text=BODY + " copyright 2025")
    curr = Snapshot("u", "about", text=BODY + " copyright 2026")
    assert not diff_snapshots(prev, curr).significant


def test_real_rewrite_is_significant():
    prev = Snapshot("u", "about", text=BODY)
    curr = Snapshot("u", "about", text=BODY + " " + " ".join(f"new{i}" for i in range(40)))
    v = diff_snapshots(prev, curr)
    assert v.significant and not v.redesign


def test_added_case_study_and_promotion_on_team_page(today):
    prev = Snapshot("u", "case_studies", items={"a": "One", "b": "Two"})
    curr = Snapshot("u", "case_studies", items={"a": "One", "b": "Two", "c": "Three"})
    sigs = site_signals(prev, curr, RuleSiteClassifier(), today)
    assert [s.event_type for s in sigs] == ["new_work"]

    team_prev = Snapshot("t", "team", people={"Ann": "Producer"})
    team_curr = Snapshot("t", "team", people={"Ann": "Executive Producer"})
    assert diff_snapshots(team_prev, team_curr).facts["promoted"]


def test_role_formatting_change_is_not_a_promotion():
    prev = Snapshot("t", "team", people={"Ann": "Head of  Production"})
    curr = Snapshot("t", "team", people={"Ann": "head of production"})
    assert not diff_snapshots(prev, curr).significant


def test_redesign_is_never_promoted(today):
    prev = Snapshot("u", "services", items={f"o{i}": f"Old {i}" for i in range(6)})
    curr = Snapshot("u", "services", items={f"n{i}": f"New {i}" for i in range(6)})
    assert diff_snapshots(prev, curr).redesign
    assert site_signals(prev, curr, RuleSiteClassifier(), today) == []
