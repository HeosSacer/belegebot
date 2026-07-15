"""Message construction for DUO (SPEC F7, §4.1, §4.2).

Scaffold: build_message is pure — assert structure without touching the
network. The actual send() is faked at the SMTP boundary. Skipped until M1.
"""

import pytest

pytestmark = pytest.mark.skip(reason="scaffold: M1 not yet implemented")


def test_message_is_freshly_constructed_single_attachment():
    """build_message → exactly one attachment; a brand-new message, never a
    forwarded/relayed original (F7, §4.1)."""


def test_from_is_the_authenticated_bot():
    """From is the bot identity, so envelope and header sender agree (§4.2)."""


def test_pdf_and_xml_get_correct_mime_type():
    """.pdf → application/pdf, .xml → application/xml on the attachment part."""


def test_target_address_never_appears_in_logs():
    """Guardrail placeholder: the DATEV target is secret and must be redacted
    everywhere it could surface (§9)."""
