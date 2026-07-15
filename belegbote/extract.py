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

from dataclasses import dataclass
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
    raise NotImplementedError


def extract_attachments(
    msg: Message, size_floor: int = DEFAULT_SIZE_FLOOR
) -> tuple[list[Attachment], list[Rejected]]:
    """Return (kept, rejected) for a parsed message.

    kept: attachments passing the type + size-floor + max-size filters.
    rejected: everything seen-but-not-kept, with a reason, so the digest and
    review queue can account for it (§4.3, F13).
    """
    raise NotImplementedError


def is_zugferd(payload: bytes) -> bool:
    """True if a PDF embeds factur-x.xml / zugferd-invoice.xml (§4.4).

    M2 uses this as a cheap early exit from the fallible model path; when
    structured data is present it is authoritative. Unused in M1, but the
    detection lives here so it has exactly one home.
    """
    raise NotImplementedError
