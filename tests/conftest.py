from __future__ import annotations

from datetime import date

import pytest

from buying_signals.models import Contact, Signal

TODAY = date(2026, 3, 16)


@pytest.fixture
def today() -> date:
    return TODAY


def make_contact(**kw) -> Contact:
    base = dict(contact_id="x1", full_name="Test Person", job_title="VP Marketing",
                company="Acme Studio", company_domain="acmestudio.example.com",
                tier="A", rank=1)
    base.update(kw)
    return Contact(**base)


def make_signal(type_: str, summary: str, event_date=TODAY, **kw) -> Signal:
    return Signal(type=type_, summary=summary, event_date=event_date, detected_on=TODAY,
                  source="test", **kw)
