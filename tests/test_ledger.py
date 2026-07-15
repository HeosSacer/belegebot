"""Ledger dedup + audit semantics (SPEC F5, F8, §7.1, §11).

Scaffold: uses an in-memory / tmp_path SQLite DB, no network. Skipped for now.
"""

import pytest

pytestmark = pytest.mark.skip(reason="scaffold: M1 not yet implemented")


def test_connect_applies_schema():
    """connect() on a fresh path creates both `sent` and `review` tables (§11)."""


def test_already_sent_roundtrip():
    """record_sent then already_sent(same digest) is True; unknown digest is False (F5)."""


def test_record_sent_is_idempotent():
    """Re-recording the same digest does not raise and does not duplicate rows.

    This backs the at-least-once design: a re-send after a crash must not blow
    up on the ledger write (§7.1)."""


def test_record_review_is_visible():
    """record_review(reason=too_big) inserts a queryable row — nothing silently
    dropped (§4.3, GoBD)."""
