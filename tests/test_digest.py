"""Digest rendering — the liveness path (SPEC §8, F10, §12).

Scaffold: pure rendering tests. The zero-activity path is explicitly covered
because it is the liveness mechanism and never runs during development (§12).
Skipped until M1.
"""

import inspect

from belegbote.digest import RunReport, build_digest, subject_line

USER = "datev-bot@example.test"
DIGEST_TO = "human@example.test"


def test_zero_activity_still_produces_a_digest():
    """An empty RunReport still renders a full digest — its absence is the alarm
    (§8, §12). THE test that never runs in dev, so pin it here first."""
    msg = build_digest(USER, DIGEST_TO, RunReport())
    assert msg["To"] == DIGEST_TO
    assert msg["From"] == USER
    assert msg["Subject"] == "[belegbote] 0 sent, 0 skipped, 0 errors [ok]"
    assert msg.get_content().strip() != ""


def test_subject_marks_ok_when_no_errors():
    """subject_line(report with no errors) contains [ok]."""
    report = RunReport(sent=["a.pdf"], skipped=["b.pdf"])
    assert subject_line(report) == "[belegbote] 1 sent, 1 skipped, 0 errors [ok]"


def test_subject_marks_errors_when_present():
    """subject_line(report with errors) contains [ERRORS] (F11 driver)."""
    report = RunReport(sent=["a.pdf"], errors=["smtp exploded"])
    assert subject_line(report) == "[belegbote] 1 sent, 0 skipped, 1 errors [ERRORS]"
    assert report.has_errors is True


def test_target_address_is_redacted_from_body():
    """The DATEV target never appears in subject or body (§9).

    build_digest is safe by construction: it takes no target parameter, so it has
    no channel to leak one. This test pins that — if someone later threads the
    target into the signature, it fails. The caller-side redaction test is Plan 2's.
    """
    target = "duo-eingang-abc123@datev.example"
    assert "target" not in inspect.signature(build_digest).parameters

    report = RunReport(sent=["2026-07-15_vendor.example_rechnung_deadbeef.pdf"])
    msg = build_digest(USER, DIGEST_TO, report)
    assert target not in msg.get_content()
    assert target not in msg["Subject"]


def test_body_lists_sent_skipped_review_and_errors():
    """Digest body accounts for every category so nothing is invisible (§8)."""
    report = RunReport(
        sent=["2026-07-15_vendor.example_rechnung_deadbeef.pdf"],
        skipped=["dup.pdf (already sent)"],
        review=["huge.pdf (too_big: 25000000 bytes)"],
        errors=["tiny.pdf: smtp exploded"],
    )
    body = build_digest(USER, DIGEST_TO, report).get_content()
    assert "2026-07-15_vendor.example_rechnung_deadbeef.pdf" in body
    assert "dup.pdf (already sent)" in body
    assert "huge.pdf (too_big: 25000000 bytes)" in body
    assert "tiny.pdf: smtp exploded" in body


def test_review_count_is_in_the_body_not_the_subject():
    """The subject format is fixed at sent/skipped/errors (§8); review lives in the body."""
    report = RunReport(review=["huge.pdf (too_big)"])
    msg = build_digest(USER, DIGEST_TO, report)
    assert msg["Subject"] == "[belegbote] 0 sent, 0 skipped, 0 errors [ok]"
    assert "huge.pdf (too_big)" in msg.get_content()


def test_dry_run_is_marked_in_the_subject():
    """A --dry-run digest must never be mistaken for a real run (F12)."""
    msg = build_digest(USER, DIGEST_TO, RunReport(), dry_run=True)
    assert msg["Subject"].startswith("[belegbote] [DRY-RUN]")
