"""SQLite ledger: dedup cache + audit trail. NOT the record of record — DUO is (§3).

Losing this DB must be survivable: the datev-sent Gmail label alone still
prevents re-sends (§7.3). Two tables per SPEC §11: `sent` and `review`.

At-least-once is deliberate (§7.1): callers write to `sent` AFTER a successful
SMTP send, never before. A crash in that window re-sends — a visible duplicate
in DUO costs a human ten seconds; a silently missed invoice costs a
Jahresabschluss. Do NOT add two-phase commit here.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS sent (
    sha256     TEXT PRIMARY KEY,   -- of attachment bytes, not the message
    filename   TEXT NOT NULL,      -- as sent to DATEV
    orig_name  TEXT,
    msg_uid    TEXT,
    list_id    TEXT,               -- which group it came via
    sender     TEXT,
    subject    TEXT,
    size_bytes INTEGER,
    sent_at    TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS review (
    sha256      TEXT PRIMARY KEY,
    reason      TEXT NOT NULL,      -- too_big | not_beleg | low_confidence | error
    confidence  REAL,
    model_json  TEXT,               -- full model output, audit trail (M2)
    prompt_ver  TEXT,
    seen_at     TEXT NOT NULL,
    resolved_at TEXT
);
"""


def connect(path: str) -> sqlite3.Connection:
    """Open the ledger, creating parent dirs if needed and applying SCHEMA."""
    if path != ":memory:":
        Path(path).parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path)
    db.executescript(SCHEMA)
    db.commit()
    return db


def already_sent(db: sqlite3.Connection, sha256_hex: str) -> bool:
    """True if this attachment digest is already recorded as sent (F5)."""
    return db.execute(
        "SELECT 1 FROM sent WHERE sha256 = ?", (sha256_hex,)
    ).fetchone() is not None


def record_sent(
    db: sqlite3.Connection,
    *,
    sha256_hex: str,
    filename: str,
    orig_name: str,
    msg_uid: str,
    list_id: str | None,
    sender: str,
    subject: str,
    size_bytes: int,
    sent_at: str,
) -> None:
    """Insert a `sent` row. Called ONLY after a successful send (§7.1). Idempotent."""
    # OR IGNORE: at-least-once means a crash between send and this write causes a
    # re-send, whose ledger write must not raise (§7.1).
    db.execute(
        "INSERT OR IGNORE INTO sent"
        " (sha256, filename, orig_name, msg_uid, list_id, sender, subject, size_bytes, sent_at)"
        " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (sha256_hex, filename, orig_name, msg_uid, list_id, sender, subject, size_bytes, sent_at),
    )
    db.commit()


def record_review(
    db: sqlite3.Connection,
    *,
    sha256_hex: str,
    reason: str,
    seen_at: str,
    confidence: float | None = None,
    model_json: str | None = None,
    prompt_ver: str | None = None,
) -> None:
    """Record something diverted to the review queue so it stays visible (§4.3, GoBD).

    reason ∈ {too_big, not_beleg, low_confidence, error}. M1 uses too_big|error;
    M2 fills confidence / model_json / prompt_ver.
    """
    # OR IGNORE keeps the FIRST seen_at: an unresolved item is re-seen every run,
    # and the original sighting is the audit-relevant one (§4.3).
    db.execute(
        "INSERT OR IGNORE INTO review"
        " (sha256, reason, confidence, model_json, prompt_ver, seen_at)"
        " VALUES (?, ?, ?, ?, ?, ?)",
        (sha256_hex, reason, confidence, model_json, prompt_ver, seen_at),
    )
    db.commit()
