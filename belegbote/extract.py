"""MIME → attachments, plus ZUGFeRD / E-Rechnung detection. Pure; testable offline.

Filtering rules (SPEC F2–F4):
  - Keep only .pdf and .xml attachments; ignore everything else (F2).
  - Drop below the size floor (default 8 KB) — signature images, logos (F3).
  - Reject above 20 MB — route to the review queue, never truncate or split (F4).

Filenames arrive RFC 2047-encoded and with umlauts; decode before use (§12).
Hash the attachment BYTES, never the message — Google rewrites headers per
recipient, so message-level hashes differ for identical invoices (§4.2).
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from email.header import decode_header
from email.message import Message

KEEP_EXT = {".pdf", ".xml"}
MAX_BYTES = 20 * 1024 * 1024  # DATEV hard cap; per-mail == per-document for us (§4.1)
DEFAULT_SIZE_FLOOR = 8 * 1024


@dataclass(frozen=True)
class Attachment:
    """One extracted attachment. `ext` is lowercased and includes the dot."""

    orig_name: str
    payload: bytes
    ext: str


@dataclass(frozen=True)
class Rejected:
    """An attachment that was seen but not forwarded, with a recorded reason.

    reason ∈ {too_small, too_big}. Oversize items belong in the review queue
    (F4); nothing is ever silently dropped (§4.3, GoBD).
    """

    orig_name: str
    size_bytes: int
    reason: str


def decode_filename(raw: str) -> str:
    """Decode an RFC 2047-encoded attachment filename to a plain str (§12)."""
    if not raw:
        return ""
    out: list[str] = []
    for chunk, charset in decode_header(raw):
        if isinstance(chunk, bytes):
            out.append(chunk.decode(charset or "utf-8", errors="replace"))
        else:
            out.append(chunk)
    return "".join(out)


def extract_attachments(
    msg: Message, size_floor: int = DEFAULT_SIZE_FLOOR
) -> tuple[list[Attachment], list[Rejected]]:
    """Return (kept, rejected) for a parsed message.

    kept: attachments passing the type + size-floor + max-size filters.
    rejected: everything seen-but-not-kept, with a reason, so the digest and
    review queue can account for it (§4.3, F13).
    """
    kept: list[Attachment] = []
    rejected: list[Rejected] = []
    for part in msg.walk():
        if part.get_content_maintype() == "multipart":
            continue
        raw_name = part.get_filename()
        if not raw_name:
            continue
        name = decode_filename(raw_name)
        ext = os.path.splitext(name)[1].lower()
        if ext not in KEEP_EXT:
            continue  # F2: ignore everything that is not a Beleg candidate
        payload = part.get_payload(decode=True)
        if payload is None:
            continue
        size = len(payload)
        if size > MAX_BYTES:
            # F4: never truncate or split — hand it to the review queue.
            rejected.append(Rejected(orig_name=name, size_bytes=size, reason="too_big"))
        elif size < size_floor:
            # F3: signature images, logos, and other sub-floor noise.
            rejected.append(Rejected(orig_name=name, size_bytes=size, reason="too_small"))
        else:
            kept.append(Attachment(orig_name=name, payload=payload, ext=ext))
    return kept, rejected


def is_zugferd(payload: bytes) -> bool:
    """True if a PDF embeds factur-x.xml / zugferd-invoice.xml (§4.4).

    M2 uses this as a cheap early exit from the fallible model path; when
    structured data is present it is authoritative. Unused in M1, but the
    detection lives here so it has exactly one home.
    """
    raise NotImplementedError
