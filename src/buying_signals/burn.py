"""The burn ledger: a signal used in a SENT email is never offered again for that contact.

Re-using a hook produces the same copy as last time. A prompt rule ("don't reuse previous
angles") does not hold up: a model that can still see a signal will sometimes pick it.
So the rule is enforced by withholding: burned signals are filtered out before ranking,
and nothing downstream can pick what it cannot see.

Three rules:
* Burn on SEND, never on selection or preview. Previews nobody read must not spend hooks.
* No expiry. Once used, a signal is gone for that contact for good.
* Fail open. If the ledger cannot be read, treat nothing as burned. The fallback is the
  behaviour before the ledger existed, never an empty hook pool.
"""

from __future__ import annotations

import sqlite3
from datetime import date
from typing import Dict, Iterable, List, Sequence, Set

from .models import Signal

_SCHEMA = """
CREATE TABLE IF NOT EXISTS signal_use (
    contact_id TEXT NOT NULL,
    signal_key TEXT NOT NULL,
    signal_type TEXT,
    used_on TEXT,
    PRIMARY KEY (contact_id, signal_key)
)
"""


class BurnLedger:
    """SQLite-backed record of which signals have opened an email to which contact."""

    def __init__(self, path: str = ":memory:") -> None:
        self._db = sqlite3.connect(path)
        self._db.execute(_SCHEMA)

    def record_send(self, contact_id: str, signal: Signal, sent_on: date) -> None:
        """Burn `signal` for `contact_id`. Idempotent: a resend writes nothing new."""
        self._db.execute(
            "INSERT OR IGNORE INTO signal_use VALUES (?, ?, ?, ?)",
            (contact_id, signal.key(), signal.type, sent_on.isoformat()),
        )
        self._db.commit()

    def burned_keys(self, contact_ids: Iterable[str]) -> Dict[str, Set[str]]:
        """{contact_id: {signal_key, ...}} for a batch. Returns {} on any read failure."""
        ids = [c for c in contact_ids if c]
        if not ids:
            return {}
        out: Dict[str, Set[str]] = {}
        try:
            marks = ",".join("?" * len(ids))
            rows = self._db.execute(
                f"SELECT contact_id, signal_key FROM signal_use WHERE contact_id IN ({marks})",
                ids,
            ).fetchall()
        except sqlite3.Error:
            return {}
        for cid, key in rows:
            out.setdefault(cid, set()).add(key)
        return out

    def count(self) -> int:
        """Total burned (contact, signal) pairs."""
        return self._db.execute("SELECT COUNT(*) FROM signal_use").fetchone()[0]


def drop_burned(signals: Sequence[Signal], burned: Set[str]) -> List[Signal]:
    """Signals still usable as a hook, order preserved."""
    if not burned:
        return list(signals)
    return [s for s in signals if s.key() not in burned]
