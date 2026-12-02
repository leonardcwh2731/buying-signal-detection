"""End-to-end demo on synthetic fixtures. No API keys, no network.

Day 1: refresh the ranked window, show every rule firing, pick a hook per contact.
Then "send" three emails, which burns their hooks.
Day 2: refresh again and show that the burned hooks are never offered twice.
"""

from __future__ import annotations

import json
import textwrap
from datetime import date, timedelta
from pathlib import Path

from buying_signals.burn import BurnLedger
from buying_signals.function_fit import fit_reason
from buying_signals.refresh import RefreshReport, persist, run_refresh
from buying_signals.sources import FixtureSources, load_contacts

SAMPLE = Path(__file__).resolve().parent.parent / "data" / "sample"
WINDOW = 10  # demo window; production's daily run (off by default) uses the top 100
EMAILS_TO_SEND = 3


def rule(title: str) -> None:
    print(f"\n{title}\n" + "-" * len(title))


def short(text: str, width: int = 70) -> str:
    return textwrap.shorten(text, width=width, placeholder="...")


def who(r) -> str:
    c = r.contact
    return f"{c.full_name} ({c.job_title}, {c.company})"


def print_rules(report: RefreshReport, title: str) -> None:
    rule(title)
    for r in report.results:
        name = r.contact.full_name
        for s in r.pruned:
            when = s.event_date.isoformat() if s.event_date else "undated"
            print(f"  [stale]     {name}: dropped stored {s.type} ({when}): {short(s.summary, 50)}")
        for dropped, kept in r.duplicates:
            print(f"  [duplicate] {name}: dropped {dropped.type} '{short(dropped.summary, 38)}'")
            print(f"              same story as {kept.type} '{short(kept.summary, 38)}'")
        for s in r.unfit:
            print(f"  [unfit]     {name}: {fit_reason(s, r.contact.job_title)}")
        for s in r.burned:
            print(f"  [burned]    {name}: {s.type} already used in a sent email")


def print_hooks(report: RefreshReport, title: str) -> None:
    rule(title)
    for r in sorted(report.results, key=lambda x: x.hook.score, reverse=True):
        h = r.hook
        print(f"  {h.score:4.2f}  {who(r)}")
        print(f"        -> {short(h.reason, 92)}")


def main() -> None:
    meta = json.loads((SAMPLE / "meta.json").read_text())
    today = date.fromisoformat(meta["demo_today"])
    contacts = load_contacts(SAMPLE)
    sources = FixtureSources(SAMPLE)
    ledger = BurnLedger()

    print(f"Buying-signal refresh demo  |  today = {today}  |  {len(contacts)} contacts")
    report = run_refresh(contacts, sources, ledger, today, window=WINDOW)
    skipped = len(contacts) - report.window_size
    print(f"Window: top {report.window_size} reachable contacts by rank "
          f"(buyers first, connectors top up; {skipped} left out: Tier D/E or past the window). "
          f"All {report.window_size} refreshed; no age-based skips.")

    rule(f"Signal feed, day 1 ({today})")
    for r in report.results:
        print(f"  {who(r)}")
        if not r.signals:
            print("      (no current signals)")
        for s in sorted(r.signals, key=lambda x: x.event_date or today, reverse=True):
            when = s.event_date.isoformat() if s.event_date else "undated"
            tag = f" [{s.event_type or s.department}]" if (s.event_type or s.department) else ""
            print(f"      {s.type:<13} {when}{tag}  {short(s.summary, 60)}")

    rule("Website diffs (static snapshots)")
    for url, outcome, why in report.site_log:
        page = url.split("://", 1)[-1]
        print(f"  {page:<46} {outcome:<18} {why}")

    print_rules(report, "Rules that fired")
    calls = sources.calls
    print(f"\n  Company lookups: news {calls['news']}x, jobs {calls['jobs']}x, "
          f"site {calls['site']}x for {report.window_size} contacts "
          f"(once per company, not per contact)")

    print_hooks(report, "Best hook per contact, day 1")

    persist(report)
    to_send = sorted((r for r in report.results if r.hook.signal),
                     key=lambda r: r.hook.score, reverse=True)[:EMAILS_TO_SEND]
    rule(f"Sending {len(to_send)} emails (burns their hooks)")
    for r in to_send:
        ledger.record_send(r.contact.contact_id, r.hook.signal, today)
        print(f"  sent to {r.contact.full_name}: opened on {r.hook.signal.type}")
    print(f"  burn ledger now holds {ledger.count()} (contact, signal) pairs")

    tomorrow = today + timedelta(days=1)
    report2 = run_refresh(contacts, sources, ledger, tomorrow, window=WINDOW)
    print_rules(report2, f"Day 2 ({tomorrow}): rules that fired")
    rule("Day 2: hooks for the contacts we just emailed")
    sent_ids = {r.contact.contact_id for r in to_send}
    for r in report2.results:
        if r.contact.contact_id in sent_ids:
            print(f"  {who(r)}\n        -> {short(r.hook.reason, 92)}")

    hooks = sum(1 for r in report.results if r.hook.signal)
    total = sum(len(r.signals) for r in report.results)
    rule("Summary (demo output)")
    print(f"  contacts refreshed: {report.window_size}   signals kept: {total}   "
          f"contacts with a usable hook: {hooks}/{report.window_size}")
    print(f"  stale pruned: {sum(len(r.pruned) for r in report.results)}   "
          f"duplicates dropped: {sum(len(r.duplicates) for r in report.results)}   "
          f"unfit rejected: {sum(len(r.unfit) for r in report.results)}")


if __name__ == "__main__":
    main()
