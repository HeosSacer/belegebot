"""IMAP boundary: search, fetch, label. Faked at this boundary in unit tests (SPEC §12).

Gmail specifics that are load-bearing (§4.2):
  - Read from "[Gmail]/All Mail" so nothing is ever missed.
  - Search with X-GM-RAW, filtered by List-ID and excluding -label:datev-sent (F1).
    Gmail's own search syntax over IMAP is far better than IMAP's native SEARCH,
    and `list:` is how one mailbox serves both groups distinctly.
  - NEVER delete or move mail; only ADD the datev-sent label (§4.3, GoBD:
    preserve the original in All Mail).
"""

from __future__ import annotations

import imaplib

IMAP_HOST = "imap.gmail.com"
ALL_MAIL = "[Gmail]/All Mail"
DONE_LABEL = "datev-sent"


def connect(user: str, app_password: str) -> imaplib.IMAP4_SSL:
    """Open an authenticated IMAP4_SSL session and select All Mail.

    app_password is the 16-char Gmail App Password with spaces already stripped
    (§4.2). Requires 2SV on the account — this is what lets us avoid OAuth.
    """
    raise NotImplementedError


def search(imap: imaplib.IMAP4_SSL, query: str) -> list[bytes]:
    """Return candidate message UIDs via X-GM-RAW.

    The effective query appends `has:attachment -label:datev-sent` to the
    caller's GMAIL_QUERY (default `list:invoice.newgate.de`). The -label:
    exclusion keeps the run idempotent even if the ledger DB is lost (§7.3).
    """
    raise NotImplementedError


def fetch(imap: imaplib.IMAP4_SSL, uid: bytes) -> bytes:
    """Fetch the full RFC822 bytes for one message UID."""
    raise NotImplementedError


def label_done(imap: imaplib.IMAP4_SSL, uid: bytes) -> None:
    """Apply the datev-sent Gmail label via +X-GM-LABELS.

    Call ONLY when every attachment on the message sent successfully (F9).
    Redundant with the ledger by design: the label survives DB loss, the
    ledger survives label mishaps; both together are sufficient (§7.3).
    """
    raise NotImplementedError
