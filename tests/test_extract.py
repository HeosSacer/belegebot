"""Extraction / filtering / ZUGFeRD detection (SPEC F2–F4, §4.4, §12).

Scaffold: each case names a fixture and the behaviour it pins down. Bodies are
skipped until M1 is implemented. No network — parse fixture .eml bytes only.
"""

import pytest

pytestmark = pytest.mark.skip(reason="scaffold: M1 not yet implemented")


def test_plain_pdf_is_extracted():
    """plain_pdf.eml → exactly one .pdf Attachment, correct bytes (F2)."""


def test_xrechnung_bare_xml_is_extracted():
    """xrechnung_xml.eml → the .xml is kept (F2, §4.4)."""


def test_inline_pdf_is_extracted():
    """inline_pdf.eml → Content-Disposition: inline PDF is still extracted (F2, §12)."""


def test_multi_attachment_yields_each():
    """multi_attachment.eml → every qualifying attachment is returned (per-item isolation)."""


def test_signature_image_is_dropped():
    """signature_only.eml → nothing kept; image is not a Beleg (F2), and the small
    inline part is below the size floor (F3, F13)."""


def test_below_size_floor_is_rejected():
    """An attachment under SIZE_FLOOR_BYTES is rejected with reason=too_small (F3)."""


def test_oversize_is_rejected_for_review():
    """oversize_25mb.eml → Rejected(reason=too_big); never truncated or split (F4)."""


def test_encoded_filename_is_decoded():
    """encoded_filename.eml → RFC 2047 + umlaut filename decodes to a plain str (§12)."""


def test_zugferd_pdf_detected():
    """zugferd_pdf.eml → is_zugferd(payload) is True (§4.4)."""
