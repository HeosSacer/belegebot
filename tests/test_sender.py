"""Message construction for DUO (SPEC F7, §4.1, §4.2).

Scaffold: build_message is pure — assert structure without touching the
network. The actual send() is faked at the SMTP boundary. Skipped until M1.
"""

import pytest
from email import message_from_bytes, policy

from belegbote.sender import build_message

USER = "datev-bot@example.test"
TARGET = "duo-eingang-abc123@datev.example"
PAYLOAD = b"%PDF-1.4\n" + b"0" * 1000


def _parsed(msg):
    return message_from_bytes(msg.as_bytes(), policy=policy.default)


def test_message_is_freshly_constructed_single_attachment():
    """build_message → exactly one attachment; a brand-new message, never a
    forwarded/relayed original (F7, §4.1)."""
    msg = build_message(USER, TARGET, "invoice.pdf", PAYLOAD, "invoice.pdf")
    parsed = _parsed(msg)
    attachments = [p for p in parsed.walk() if p.get_filename()]
    assert len(attachments) == 1
    assert attachments[0].get_filename() == "invoice.pdf"
    assert attachments[0].get_payload(decode=True) == PAYLOAD
    # Never a relay: no forwarded envelope survives into the new message (§4.1).
    assert "message/rfc822" not in {p.get_content_type() for p in parsed.walk()}
    assert parsed["Resent-From"] is None


def test_from_is_the_authenticated_bot():
    """From is the bot identity, so envelope and header sender agree (§4.2)."""
    msg = build_message(USER, TARGET, "invoice.pdf", PAYLOAD, "invoice.pdf")
    assert msg["From"] == USER
    assert msg["To"] == TARGET


@pytest.mark.parametrize(
    "filename,expected",
    [
        ("invoice.pdf", "application/pdf"),
        ("INVOICE.PDF", "application/pdf"),
        ("xrechnung.xml", "application/xml"),
        ("XRECHNUNG.XML", "application/xml"),
    ],
)
def test_pdf_and_xml_get_correct_mime_type(filename, expected):
    """.pdf → application/pdf, .xml → application/xml on the attachment part."""
    msg = build_message(USER, TARGET, filename, PAYLOAD, filename)
    parsed = _parsed(msg)
    attachment = next(p for p in parsed.walk() if p.get_filename())
    assert attachment.get_content_type() == expected


def test_body_carries_no_meaning():
    """DUO discards the inbound body — only attachments survive (§4.1).

    The message is multipart/mixed with the attachment as its only part; nothing
    depends on body text, so none is invented.
    """
    msg = build_message(USER, TARGET, "invoice.pdf", PAYLOAD, "invoice.pdf")
    parsed = _parsed(msg)
    assert parsed.get_content_type() == "multipart/mixed"
    assert len([p for p in parsed.walk() if p.get_content_maintype() != "multipart"]) == 1


@pytest.mark.skip(reason="Plan 2: build_message has no logging surface; redaction lands with send()/cli")
def test_target_address_never_appears_in_logs():
    """Guardrail placeholder: the DATEV target is secret and must be redacted
    everywhere it could surface (§9)."""
