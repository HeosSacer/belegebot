"""Composable MIME builders for belegbote tests (SPEC §12).

No .eml files are committed. The bytes only need to exercise MIME structure,
not carry real data, and synthetic parts keep live vendor mail — and any PII —
out of a public repo by construction (§9). The 25 MB oversize case is built in
memory and never enters git.

Each test states its own MIME shape by composing parts, rather than pointing at
an opaque file. Addresses use .example / .test and are never real.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from email.message import EmailMessage

PDF_MAGIC = b"%PDF-1.4\n"
PNG_MAGIC = b"\x89PNG\r\n\x1a\n"


def _padded(head: bytes, size: int, filler: bytes = b"0") -> bytes:
    """`head` padded with `filler` to exactly `size` bytes (truncated if smaller)."""
    if size <= len(head):
        return head[:size]
    return head + filler * (size - len(head))


def pdf_bytes(size: int = 12_000) -> bytes:
    """Bytes that look enough like a PDF for extraction, padded to `size`."""
    return _padded(PDF_MAGIC, size)


def xml_bytes(size: int = 12_000) -> bytes:
    """A minimal XRechnung-shaped XML document padded to `size` (§4.4)."""
    head = b'<?xml version="1.0" encoding="UTF-8"?>\n<Invoice><!--'
    tail = b'--></Invoice>'
    if size <= len(head) + len(tail):
        return head + tail
    return head + b"x" * (size - len(head) - len(tail)) + tail


def png_bytes(size: int = 900) -> bytes:
    """Bytes that look like a PNG — a signature image, never a Beleg (F2)."""
    return _padded(PNG_MAGIC, size)


@dataclass(frozen=True)
class Part:
    """One attachment to hang on a built message."""

    filename: str
    payload: bytes
    maintype: str
    subtype: str
    disposition: str = "attachment"


def pdf_part(filename: str = "invoice.pdf", size: int = 12_000) -> Part:
    return Part(filename, pdf_bytes(size), "application", "pdf")


def xml_part(filename: str = "invoice.xml", size: int = 12_000) -> Part:
    return Part(filename, xml_bytes(size), "application", "xml")


def image_part(filename: str = "signature.png", size: int = 900) -> Part:
    return Part(filename, png_bytes(size), "image", "png")


def inline_pdf_part(filename: str = "inline.pdf", size: int = 12_000) -> Part:
    """A PDF sent Content-Disposition: inline — still a Beleg, still extracted (F2)."""
    return Part(filename, pdf_bytes(size), "application", "pdf", disposition="inline")


def make_mail(
    *,
    sender: str = "Vendor GmbH <billing@vendor.example>",
    subject: str = "Rechnung 123",
    parts: Sequence[Part] = (),
    list_id: str | None = None,
) -> EmailMessage:
    """Build a message with a text body plus `parts` as attachments.

    `list_id` mimics the header a Google Group stamps (§4.2). It is a fake
    value — the real List-ID is never committed (§9).
    """
    msg = EmailMessage()
    msg["From"] = sender
    msg["To"] = "datev-bot@example.test"
    msg["Subject"] = subject
    if list_id is not None:
        msg["List-ID"] = list_id
    msg.set_content("Anbei die Rechnung.")
    for part in parts:
        msg.add_attachment(
            part.payload,
            maintype=part.maintype,
            subtype=part.subtype,
            filename=part.filename,
            disposition=part.disposition,
        )
    return msg
