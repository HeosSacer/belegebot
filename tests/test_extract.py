"""Extraction / filtering / ZUGFeRD detection (SPEC F2–F4, §4.4, §12).

Scaffold: each case names a fixture and the behaviour it pins down. Bodies are
skipped until M1 is implemented. No network — parse fixture .eml bytes only.
"""

import pytest
from conftest import image_part, inline_pdf_part, make_mail, pdf_bytes, pdf_part, xml_part

from belegbote.extract import Rejected, decode_filename, extract_attachments


def test_encoded_filename_is_decoded():
    """RFC 2047 + umlaut filenames decode to a plain str (§12)."""
    assert decode_filename("=?utf-8?q?Rechnung=5FGeb=C3=BChren.pdf?=") == "Rechnung_Gebühren.pdf"
    assert decode_filename("=?utf-8?b?UmVjaG51bmcgw7xiZXIucGRm?=") == "Rechnung über.pdf"
    assert decode_filename("=?iso-8859-1?q?Geb=FChren.pdf?=") == "Gebühren.pdf"


def test_decode_filename_is_idempotent_and_total():
    """Already-plain input passes through unchanged, and empty input never raises.

    get_filename() under policy.default already decodes, so decode_filename runs
    on output that may need no decoding at all (§12).
    """
    assert decode_filename("plain.pdf") == "plain.pdf"
    assert decode_filename("Rechnung_Gebühren.pdf") == "Rechnung_Gebühren.pdf"
    assert decode_filename("") == ""
    once = decode_filename("=?utf-8?q?Geb=C3=BChren.pdf?=")
    assert decode_filename(once) == once


def test_plain_pdf_is_extracted():
    """A plain PDF attachment → exactly one .pdf Attachment, correct bytes (F2)."""
    payload = pdf_bytes(12_000)
    msg = make_mail(parts=[pdf_part("invoice.pdf", 12_000)])
    kept, rejected = extract_attachments(msg)
    assert rejected == []
    assert len(kept) == 1
    assert kept[0].orig_name == "invoice.pdf"
    assert kept[0].ext == ".pdf"
    assert kept[0].payload == payload


def test_xrechnung_bare_xml_is_extracted():
    """A bare .xml XRechnung is kept (F2, §4.4)."""
    msg = make_mail(parts=[xml_part("xrechnung.xml", 12_000)])
    kept, rejected = extract_attachments(msg)
    assert rejected == []
    assert [(a.orig_name, a.ext) for a in kept] == [("xrechnung.xml", ".xml")]


def test_inline_pdf_is_extracted():
    """Content-Disposition: inline PDF is still extracted (F2, §12)."""
    msg = make_mail(parts=[inline_pdf_part("inline.pdf", 12_000)])
    kept, _ = extract_attachments(msg)
    assert [a.orig_name for a in kept] == ["inline.pdf"]


def test_multi_attachment_yields_each():
    """Every qualifying attachment is returned; non-Belege are ignored (F2)."""
    msg = make_mail(
        parts=[
            pdf_part("one.pdf", 12_000),
            xml_part("two.xml", 12_000),
            image_part("logo.png", 12_000),
        ]
    )
    kept, _ = extract_attachments(msg)
    assert [a.orig_name for a in kept] == ["one.pdf", "two.xml"]


def test_extension_matching_is_case_insensitive():
    """A vendor shouting .PDF is still a Beleg; ext is normalised lowercase (F2)."""
    msg = make_mail(parts=[pdf_part("INVOICE.PDF", 12_000)])
    kept, _ = extract_attachments(msg)
    assert [(a.orig_name, a.ext) for a in kept] == [("INVOICE.PDF", ".pdf")]


def test_umlaut_filename_survives_extraction():
    """A umlaut attachment name reaches the caller intact (§12)."""
    msg = make_mail(parts=[pdf_part("Rechnung_Gebühren.pdf", 12_000)])
    kept, _ = extract_attachments(msg)
    assert [a.orig_name for a in kept] == ["Rechnung_Gebühren.pdf"]


def test_signature_image_is_dropped():
    """A mail carrying only a signature image → nothing kept, nothing rejected.

    An image is not a Beleg candidate at all, so F2 ignores it before size ever
    matters — it is not review-queue material (§4.3). The message ends up with
    zero kept attachments, so the caller leaves it unlabelled and counts it (F13).
    """
    msg = make_mail(parts=[image_part("signature.png", 900)])
    kept, rejected = extract_attachments(msg)
    assert kept == []
    assert rejected == []


def test_below_size_floor_is_rejected():
    """A .pdf under SIZE_FLOOR_BYTES is rejected with reason=too_small (F3)."""
    msg = make_mail(parts=[pdf_part("tiny.pdf", 100)])
    kept, rejected = extract_attachments(msg, size_floor=8192)
    assert kept == []
    assert rejected == [Rejected(orig_name="tiny.pdf", size_bytes=100, reason="too_small")]


def test_size_floor_boundary_is_inclusive():
    """Exactly at the floor is kept; one byte under is rejected (F3)."""
    at_floor = make_mail(parts=[pdf_part("at.pdf", 8192)])
    kept, rejected = extract_attachments(at_floor, size_floor=8192)
    assert [a.orig_name for a in kept] == ["at.pdf"]
    assert rejected == []

    under = make_mail(parts=[pdf_part("under.pdf", 8191)])
    kept, rejected = extract_attachments(under, size_floor=8192)
    assert kept == []
    assert [r.reason for r in rejected] == ["too_small"]


def test_oversize_is_rejected_for_review():
    """An attachment over the 20 MB cap → Rejected(too_big), never truncated (F4).

    Built in memory: a 25 MB fixture is never committed to a public repo (§12).
    """
    size = 25 * 1024 * 1024
    msg = make_mail(parts=[pdf_part("huge.pdf", size)])
    kept, rejected = extract_attachments(msg)
    assert kept == []
    assert rejected == [Rejected(orig_name="huge.pdf", size_bytes=size, reason="too_big")]


def test_mixed_message_keeps_good_and_reports_bad():
    """One bad attachment never costs a good sibling its send (§7.2)."""
    msg = make_mail(
        parts=[
            pdf_part("good.pdf", 12_000),
            pdf_part("tiny.pdf", 100),
            image_part("logo.png", 900),
        ]
    )
    kept, rejected = extract_attachments(msg)
    assert [a.orig_name for a in kept] == ["good.pdf"]
    assert [(r.orig_name, r.reason) for r in rejected] == [("tiny.pdf", "too_small")]


@pytest.mark.skip(reason="M2: is_zugferd is unused in M1 — nothing routes on it (§4.4)")
def test_zugferd_pdf_detected():
    """A ZUGFeRD PDF → is_zugferd(payload) is True (§4.4).

    Deferred to M2 with the function itself: M1 forwards every .pdf regardless,
    so detection has no caller. M2 needs real embedded-file parsing (§13 permits
    an XML parser then); a byte-scan written now would be thrown away.
    """
