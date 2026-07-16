"""Ledger dedup + audit semantics (SPEC F5, F8, §7.1, §11).

Scaffold: uses an in-memory / tmp_path SQLite DB, no network. Skipped for now.
"""

from belegbote.ledger import already_sent, connect, record_review, record_sent

ROW = dict(
    sha256_hex="a" * 64,
    filename="2026-07-15_vendor.example_rechnung_aaaaaaaa.pdf",
    orig_name="invoice.pdf",
    msg_uid="42",
    list_id="<invoice.example.test>",
    sender="billing@vendor.example",
    subject="Rechnung 123",
    size_bytes=12_000,
    sent_at="2026-07-15T02:00:00+00:00",
)


def test_connect_applies_schema():
    """connect() on a fresh path creates both `sent` and `review` tables (§11)."""
    db = connect(":memory:")
    names = {
        row[0]
        for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")
    }
    assert {"sent", "review"} <= names


def test_connect_creates_parent_directories(tmp_path):
    """StateDirectory= may not exist yet on a fresh host (§8)."""
    db_path = tmp_path / "nested" / "deeper" / "state.db"
    db = connect(str(db_path))
    assert db_path.exists()
    db.close()


def test_connect_is_reentrant_on_existing_db(tmp_path):
    """A second run against an existing DB must not wipe or fail on the schema."""
    db_path = str(tmp_path / "state.db")
    first = connect(db_path)
    record_sent(first, **ROW)
    first.close()

    second = connect(db_path)
    assert already_sent(second, ROW["sha256_hex"]) is True


def test_already_sent_roundtrip(tmp_path):
    """record_sent then already_sent(same digest) is True; unknown digest is False (F5)."""
    db = connect(str(tmp_path / "state.db"))
    assert already_sent(db, ROW["sha256_hex"]) is False
    record_sent(db, **ROW)
    assert already_sent(db, ROW["sha256_hex"]) is True
    assert already_sent(db, "b" * 64) is False


def test_record_sent_is_idempotent(tmp_path):
    """Re-recording the same digest does not raise and does not duplicate rows.

    This backs the at-least-once design: a re-send after a crash must not blow
    up on the ledger write (§7.1)."""
    db = connect(str(tmp_path / "state.db"))
    record_sent(db, **ROW)
    record_sent(db, **ROW)
    count = db.execute(
        "SELECT COUNT(*) FROM sent WHERE sha256 = ?", (ROW["sha256_hex"],)
    ).fetchone()[0]
    assert count == 1


def test_record_sent_persists_every_column(tmp_path):
    """The ledger is an audit trail (§3) — no field may be silently dropped."""
    db = connect(str(tmp_path / "state.db"))
    record_sent(db, **ROW)
    row = db.execute(
        "SELECT filename, orig_name, msg_uid, list_id, sender, subject, size_bytes, sent_at"
        " FROM sent WHERE sha256 = ?",
        (ROW["sha256_hex"],),
    ).fetchone()
    assert row == (
        ROW["filename"], ROW["orig_name"], ROW["msg_uid"], ROW["list_id"],
        ROW["sender"], ROW["subject"], ROW["size_bytes"], ROW["sent_at"],
    )


def test_record_review_is_visible(tmp_path):
    """record_review(reason=too_big) inserts a queryable row — nothing silently
    dropped (§4.3, GoBD)."""
    db = connect(str(tmp_path / "state.db"))
    record_review(
        db, sha256_hex="c" * 64, reason="too_big", seen_at="2026-07-15T02:00:00+00:00"
    )
    row = db.execute(
        "SELECT reason, confidence, resolved_at FROM review WHERE sha256 = ?", ("c" * 64,)
    ).fetchone()
    assert row == ("too_big", None, None)


def test_record_review_is_idempotent(tmp_path):
    """An unresolved oversize item is re-seen every run until a human acts (F4).

    It must not accumulate duplicate rows, and the ORIGINAL seen_at must survive
    — that timestamp is the audit trail (§4.3).
    """
    db = connect(str(tmp_path / "state.db"))
    record_review(db, sha256_hex="c" * 64, reason="too_big", seen_at="2026-07-15T02:00:00+00:00")
    record_review(db, sha256_hex="c" * 64, reason="too_big", seen_at="2026-07-16T02:00:00+00:00")
    rows = db.execute(
        "SELECT seen_at FROM review WHERE sha256 = ?", ("c" * 64,)
    ).fetchall()
    assert rows == [("2026-07-15T02:00:00+00:00",)]
