"""Job change, promotion and new-role signals, dated by the real role start date.

A different email domain does not mean someone moved recently; it usually means the
stored address is old. So moves are decided from the profile's position list only, and
every move signal carries the role start date. Two windows apply:

* DETECTION_WINDOW_DAYS: only a role that started this recently produces a new signal.
* FRESHNESS_DAYS: a stored move signal older than this is pruned on every refresh, so a
  years-old role is never framed as news.
"""

from __future__ import annotations

import re
from datetime import date, timedelta
from typing import List, Optional, Sequence

from .models import JOB_CHANGE, JOB_MOVE_TYPES, NEW_ROLE, PROMOTION, Contact, Position, Signal

DETECTION_WINDOW_DAYS = 90  # production value
FRESHNESS_DAYS = 183  # production value: roughly six months


def _norm(text: str) -> str:
    return re.sub(r"[^a-z0-9]", "", (text or "").lower())


def detect_job_moves(contact: Contact, positions: Sequence[Position], today: date) -> List[Signal]:
    """Return move signals for roles that started inside the detection window.

    * Different company, stored company no longer current -> job_change.
    * Different company, stored company still current -> new_role (they added a role).
    * Same company, one current role, title differs from stored -> promotion.
    * Same company, two or more current roles there -> new_role.
    """
    cutoff = today - timedelta(days=DETECTION_WINDOW_DAYS)
    current = [p for p in positions if p.is_current and p.start and p.title and p.company]
    stored_co = _norm(contact.company)
    current_cos = {_norm(p.company) for p in current}
    stored_still_current = stored_co in current_cos

    signals: List[Signal] = []
    for pos in current:
        if pos.start < cutoff:
            continue
        same_company = _norm(pos.company) == stored_co
        if not same_company:
            kind = NEW_ROLE if stored_still_current else JOB_CHANGE
            summary = (
                f"Added a role: {pos.title} at {pos.company}"
                if kind == NEW_ROLE
                else f"Joined {pos.company} as {pos.title} (was at {contact.company})"
            )
        else:
            open_here = sum(1 for p in current if _norm(p.company) == stored_co)
            if open_here >= 2:
                kind, summary = NEW_ROLE, f"Added a role: {pos.title} at {pos.company}"
            elif _norm(pos.title) and _norm(pos.title) != _norm(contact.job_title):
                kind = PROMOTION
                summary = f"Promoted from {contact.job_title} to {pos.title} at {pos.company}"
            else:
                continue  # same company, same title: not news
        signals.append(
            Signal(
                type=kind,
                summary=summary,
                event_date=pos.start,
                detected_on=today,
                source="linkedin_profile",
                extra={"role_start_date": pos.start.isoformat()},
            )
        )
    return signals


def latest_current_start(positions: Sequence[Position]) -> Optional[date]:
    """Start date of the newest current role, or None if nothing is datable."""
    starts = [p.start for p in positions if p.is_current and p.start]
    return max(starts) if starts else None


def prune_stale_job_signals(
    signals: Sequence[Signal], positions: Sequence[Position], today: date
) -> List[Signal]:
    """Drop stored move signals we can prove are older than FRESHNESS_DAYS.

    Keep a move signal if its own date is fresh. If it has no date, fall back to the
    contact's newest current role. Drop only when one of the two proves it old; when
    neither can be dated, keep it rather than silently losing a real change.
    Non-move signals pass through untouched.
    """
    cutoff = today - timedelta(days=FRESHNESS_DAYS)
    tenure = latest_current_start(positions)
    kept: List[Signal] = []
    for sig in signals:
        if sig.type not in JOB_MOVE_TYPES:
            kept.append(sig)
            continue
        if sig.event_date is not None:
            if sig.event_date >= cutoff:
                kept.append(sig)
            continue
        if tenure is None or tenure >= cutoff:
            kept.append(sig)
    return kept
