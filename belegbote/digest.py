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
    marker = "[ERRORS]" if report.has_errors else "[ok]"
    return (
        f"[belegbote] {len(report.sent)} sent, {len(report.skipped)} skipped, "
        f"{len(report.errors)} errors {marker}"
    )


def _section(title: str, lines: list[str]) -> str:
    """Render one digest section, naming emptiness explicitly.

    "none" beats an absent heading: on a zero-activity night the digest must
    still visibly account for every category (§8).
    """
    body = "\n".join(f"  - {line}" for line in lines) if lines else "  none"
    return f"{title} ({len(lines)}):\n{body}"


def build_digest(
    user: str, digest_to: str, report: RunReport, dry_run: bool = False
) -> EmailMessage:
    """Render the digest message. Pure; testable — including the zero-activity path (§12).

    Body lists what was sent, skipped (and why), sent to review, and errored.
    Must never leak the DATEV target address (§9).
    """
    subject = subject_line(report)
    if dry_run:
        subject = subject.replace("[belegbote] ", "[belegbote] [DRY-RUN] ", 1)

    msg = EmailMessage()
    msg["From"] = user
    msg["To"] = digest_to
    msg["Subject"] = subject
    # Every string here came from RunReport, which the caller already redacted (§9).
    msg.set_content(
        "\n\n".join(
            [
                "belegbote run report" + (" (DRY RUN — nothing was sent)" if dry_run else ""),
                _section("Sent", report.sent),
                _section("Skipped", report.skipped),
                _section("Review", report.review),
                _section("Errors", report.errors),
            ]
        )
        + "\n"
    )
    return msg
