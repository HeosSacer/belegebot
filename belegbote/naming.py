"""Collision-proof, human-skimmable filenames (SPEC F6).

Format: YYYY-MM-DD_<sender-domain>_<subject-stub>_<hash8>.<ext>

The hash8 prefix guarantees uniqueness, so DATEV never returns
DCO01253 DuplicateFileFault on a repeated filename + document type (§4.1).
Domain + date make the file skimmable in Belege online before the
Steuerberater books it.
"""

from __future__ import annotations

import re

_MAX_DOMAIN = 40
_MAX_STUB = 40


def sender_domain(sender: str) -> str:
    """Extract and sanitize the domain from a From address; 'unknown' if absent."""
    raise NotImplementedError


def subject_stub(subject: str) -> str:
    """Slugify a subject into a short, filename-safe stub (letters/digits/hyphens)."""
    raise NotImplementedError


def build_name(sender: str, subject: str, sha256_hex: str, ext: str, day: str) -> str:
    """Assemble the final filename.

    `day` (YYYY-MM-DD) is passed in rather than read from the clock so naming
    stays a pure function and tests need no time control (§12). `ext` includes
    the leading dot.
    """
    raise NotImplementedError
