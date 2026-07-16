"""Collision-proof, human-skimmable filenames (SPEC F6).

Format: YYYY-MM-DD_<sender-domain>_<subject-stub>_<hash8>.<ext>

The hash8 prefix guarantees uniqueness, so DATEV never returns
DCO01253 DuplicateFileFault on a repeated filename + document type (§4.1).
Domain + date make the file skimmable in Belege online before the
Steuerberater books it.
"""

from __future__ import annotations

import re
import unicodedata
from email.utils import parseaddr

_MAX_DOMAIN = 40
_MAX_STUB = 40

# German transliteration runs BEFORE NFKD accent-stripping: bare NFKD turns
# "Gebühren" into "gebuhren", which is not a word. Belege online is read by a
# human, so the stub should be too (F6).
_TRANSLIT = {
    "ä": "ae", "ö": "oe", "ü": "ue",
    "Ä": "Ae", "Ö": "Oe", "Ü": "Ue",
    "ß": "ss",
}


def sender_domain(sender: str) -> str:
    """Extract and sanitize the domain from a From address; 'unknown' if absent."""
    _, addr = parseaddr(sender or "")
    if "@" not in addr:
        return "unknown"
    domain = addr.rpartition("@")[2].lower()
    # Drop anything that could escape a path or break a filename (§9).
    domain = re.sub(r"[^a-z0-9.-]", "", domain).strip(".-")
    return domain[:_MAX_DOMAIN].strip(".-") or "unknown"


def subject_stub(subject: str) -> str:
    """Slugify a subject into a short, filename-safe stub (letters/digits/hyphens)."""
    text = subject or ""
    for src, dst in _TRANSLIT.items():
        text = text.replace(src, dst)
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
    text = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return text[:_MAX_STUB].strip("-") or "no-subject"


def build_name(sender: str, subject: str, sha256_hex: str, ext: str, day: str) -> str:
    """Assemble the final filename.

    `day` (YYYY-MM-DD) is passed in rather than read from the clock so naming
    stays a pure function and tests need no time control (§12). `ext` includes
    the leading dot.
    """
    return f"{day}_{sender_domain(sender)}_{subject_stub(subject)}_{sha256_hex[:8]}{ext}"
