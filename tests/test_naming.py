"""Collision-proof filename construction (SPEC F6, §4.1).

Scaffold: pure-function tests, no fixtures needed. Skipped until M1 lands.
"""

from belegbote.naming import build_name, sender_domain, subject_stub

SHA = "deadbeefcafebabe1234567890abcdef1234567890abcdef1234567890abcdef"


def test_format_is_date_domain_stub_hash_ext():
    """build_name → 'YYYY-MM-DD_<domain>_<stub>_<hash8>.<ext>' (F6)."""
    name = build_name(
        sender="Vendor GmbH <billing@vendor.example>",
        subject="Rechnung 123",
        sha256_hex=SHA,
        ext=".pdf",
        day="2026-07-15",
    )
    assert name == "2026-07-15_vendor.example_rechnung-123_deadbeef.pdf"


def test_hash8_makes_names_unique():
    """Same sender+subject+day but different bytes → different names, so DATEV
    never returns DCO01253 DuplicateFileFault (§4.1)."""
    common = dict(
        sender="billing@vendor.example", subject="Rechnung", ext=".pdf", day="2026-07-15"
    )
    first = build_name(sha256_hex="a" * 64, **common)
    second = build_name(sha256_hex="b" * 64, **common)
    assert first != second


def test_domain_sanitized_and_capped():
    """sender_domain strips angle brackets, drops unsafe chars, caps length."""
    assert sender_domain("Vendor GmbH <billing@Vendor.Example>") == "vendor.example"
    assert sender_domain("billing@vendor.example") == "vendor.example"
    assert len(sender_domain("n@" + "a" * 60 + ".example")) == 40


def test_sender_domain_no_trailing_punctuation_after_cap():
    """Truncating at _MAX_DOMAIN boundary must not leave trailing . or - (§9).

    Regression: when the 40-char slice lands on a dot, re-strip must remove it.
    39 a's + ".longtld" (47 chars total) → [:40] captures the dot → re-strip removes it.
    """
    result = sender_domain("n@" + "a" * 39 + ".longtld")
    assert result == "a" * 39  # Exact: 39 a's, no trailing dot
    assert not result.endswith(".")
    assert not result.endswith("-")
    assert len(result) <= 40


def test_domain_cannot_inject_path_separators():
    """A hostile domain must never produce a filename that escapes a directory (§9)."""
    assert sender_domain("x <y@evil/../etc.example>") == "evil..etc.example"
    name = build_name(
        sender="x <y@e/vil.example>", subject="../../etc/passwd", sha256_hex=SHA,
        ext=".pdf", day="2026-07-15",
    )
    assert "/" not in name
    assert "\\" not in name
    assert name == "2026-07-15_evil.example_etc-passwd_deadbeef.pdf"


def test_missing_domain_falls_back_to_unknown():
    """A From without a parseable domain → 'unknown', not a crash."""
    assert sender_domain("garbage") == "unknown"
    assert sender_domain("") == "unknown"


def test_umlaut_subject_slugified_safely():
    """A subject with umlauts → a filename-safe ASCII stub, transliterated (§12).

    Transliteration runs before accent-stripping: 'Gebühren' must become
    'gebuehren', not 'gebuhren' — the latter is not a German word.
    """
    assert subject_stub("Gebühren für Mai") == "gebuehren-fuer-mai"
    assert subject_stub("Straße & Größe") == "strasse-groesse"
    assert subject_stub("Rechnung Nr. 2024/07-15") == "rechnung-nr-2024-07-15"


def test_empty_subject_falls_back():
    """An unslugifiable subject still yields a usable stub, never an empty one."""
    assert subject_stub("") == "no-subject"
    assert subject_stub("   ") == "no-subject"
    assert subject_stub("!!!") == "no-subject"


def test_subject_stub_is_capped():
    assert len(subject_stub("A" * 80)) == 40


def test_day_is_injected_not_read_from_clock():
    """build_name uses the passed `day`, keeping naming pure (§12)."""
    name = build_name(
        sender="billing@vendor.example",
        subject="Rechnung",
        sha256_hex=SHA,
        ext=".pdf",
        day="1999-01-01",
    )
    assert name.startswith("1999-01-01_")
