"""Digest rendering — the liveness path (SPEC §8, F10, §12).

Scaffold: pure rendering tests. The zero-activity path is explicitly covered
because it is the liveness mechanism and never runs during development (§12).
Skipped until M1.
"""

import pytest

pytestmark = pytest.mark.skip(reason="scaffold: M1 not yet implemented")


def test_zero_activity_still_produces_a_digest():
    """An empty RunReport still renders a full digest — its absence is the alarm
    (§8, §12). THE test that never runs in dev, so pin it here first."""


def test_subject_marks_ok_when_no_errors():
    """subject_line(report with no errors) contains [ok]."""


def test_subject_marks_errors_when_present():
    """subject_line(report with errors) contains [ERRORS] (F11 driver)."""


def test_target_address_is_redacted_from_body():
    """The DATEV target never appears in subject or body (§9)."""


def test_body_lists_sent_skipped_review_and_errors():
    """Digest body accounts for every category so nothing is invisible (§8)."""
