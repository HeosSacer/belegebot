"""SMTP boundary: send one attachment per message to the DUO target. Faked in tests.

The single most load-bearing constraint in the project (§4.1):

    belegbote ALWAYS constructs a FRESH message and sends it via authenticated
    SMTP as the whitelisted bot identity. NEVER relay, NEVER forward.

DATEV validates the envelope sender (MAIL FROM), not the From: header. Plain
auto-forwarding fails two ways: it passes the vendor's address through as
sender (DUO rejects: 550 5.7.1 sender is not ...), and it re-wraps the MIME so
DUO reports "kein Anhang gefunden" even for a valid PDF under the cap.

One attachment per SMTP message (F7) — per-item failure isolation beats
batching. DUO discards the inbound body, so put no meaning in it. The DATEV
target address is a secret (§9): never log it; redact it in digests.
"""

from __future__ import annotations

import os
from email.message import EmailMessage

SMTP_HOST = "smtp.gmail.com"
SMTP_PORT = 587

# One MIME type per Belegtyp extension. Anything else is a bug upstream — extract
# only ever yields .pdf / .xml (F2) — so fall back to octet-stream rather than
# guessing, and let DUO reject it visibly.
_MIME_TYPES = {".pdf": ("application", "pdf"), ".xml": ("application", "xml")}


def build_message(
    user: str, target: str, filename: str, payload: bytes, subject: str
) -> EmailMessage:
    """Construct a fresh single-attachment message. Pure — no network (testable).

    SMTP forces From to the authenticated user, so the envelope and header
    sender agree automatically, which is exactly what DUO wants (§4.2).
    """
    msg = EmailMessage()
    msg["From"] = user
    msg["To"] = target
    msg["Subject"] = subject
    ext = os.path.splitext(filename)[1].lower()
    maintype, subtype = _MIME_TYPES.get(ext, ("application", "octet-stream"))
    # No body: DUO discards it and only attachments survive (§4.1). add_attachment
    # on a body-less message yields a clean multipart/mixed.
    msg.add_attachment(payload, maintype=maintype, subtype=subtype, filename=filename)
    return msg


def send(user: str, app_password: str, message: EmailMessage) -> None:
    """STARTTLS, authenticate as the bot, send.

    Raises on failure so the caller can isolate the item, record the error, and
    continue with its siblings (§7.2). Never swallow the exception here.
    """
    raise NotImplementedError
