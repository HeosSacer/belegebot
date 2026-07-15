"""Collision-proof filename construction (SPEC F6, §4.1).

Scaffold: pure-function tests, no fixtures needed. Skipped until M1 lands.
"""

import pytest

pytestmark = pytest.mark.skip(reason="scaffold: M1 not yet implemented")


def test_format_is_date_domain_stub_hash_ext():
    """build_name → 'YYYY-MM-DD_<domain>_<stub>_<hash8>.<ext>' (F6)."""


def test_hash8_makes_names_unique():
    """Same sender+subject+day but different bytes → different names, so DATEV
    never returns DCO01253 DuplicateFileFault (§4.1)."""


def test_domain_sanitized_and_capped():
    """sender_domain strips angle brackets, drops unsafe chars, caps length."""


def test_missing_domain_falls_back_to_unknown():
    """A From without a parseable domain → 'unknown', not a crash."""


def test_umlaut_subject_slugified_safely():
    """A subject with umlauts → a filename-safe ASCII stub (§12)."""


def test_day_is_injected_not_read_from_clock():
    """build_name uses the passed `day`, keeping naming pure (§12)."""
