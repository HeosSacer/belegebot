"""Nightly digest — the liveness signal (SPEC §8, F10).

Sent unconditionally, even on zero-activity nights: the mail arriving IS the
health check, and its ABSENCE is the alarm. Sending nothing on a quiet night
defeats the entire mechanism (§7.4). Never skip it.

The subject carries the counts and an [ok] / [ERRORS] marker. The DATEV target
address must NEVER appear in the subject or body (§9) — redact it.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from email.message import EmailMessage


@dataclass
class RunReport:
    """Accumulates outcomes across one run, for the digest and the exit code.

    Each list holds human-readable, target-redacted strings (§9). `errors`
    being non-empty is what turns the subject marker to [ERRORS] and makes the
    process exit non-zero (F11).
    """

    sent: list[str] = field(default_factory=list)
    skipped: list[str] = field(default_factory=list)  # already-sent / too-small
    review: list[str] = field(default_factory=list)    # too-big / diverted (F4)
    errors: list[str] = field(default_factory=list)

    @property
    def has_errors(self) -> bool:
        return bool(self.errors)


def subject_line(report: RunReport) -> str:
    """`[belegbote] N sent, M skipped, K errors [ok|ERRORS]`."""
    raise NotImplementedError


def build_digest(
    user: str, digest_to: str, report: RunReport, dry_run: bool = False
) -> EmailMessage:
    """Render the digest message. Pure; testable — including the zero-activity path (§12).

    Body lists what was sent, skipped (and why), sent to review, and errored.
    Must never leak the DATEV target address (§9).
    """
    raise NotImplementedError
