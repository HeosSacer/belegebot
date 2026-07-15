"""Command-line entry point: argument parsing, orchestration, exit codes.

Orchestration order (SPEC F1–F13):
  1. Load config from the environment (§10). Secrets never come from argv (§9).
  2. IMAP-search for candidates (mailbox.search).
  3. For each message: extract attachments, filter, hash, dedup, rename, send.
  4. Ledger write happens AFTER a successful send (§7.1, at-least-once).
  5. Label the message only if EVERY attachment on it succeeded (F9).
  6. Emit the digest unconditionally — even on a zero-activity run (F10, §8).
  7. Exit non-zero on any error so systemd OnFailure= fires (F11, §7.2).

--dry-run reports intended actions and sends / writes / labels nothing (F12).
"""

from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass


@dataclass(frozen=True)
class Config:
    """Runtime configuration, sourced entirely from the environment (SPEC §10).

    Secrets (app password, DATEV target) never come from argv — they would
    leak into `ps` (§9). datev_target is a bearer capability: redact it from
    every log line and digest.
    """

    gmail_user: str
    gmail_app_password: str  # 16 chars, spaces stripped defensively (§4.2)
    datev_target: str        # SECRET — redact everywhere (§9)
    digest_to: str
    gmail_query: str = "list:invoice.newgate.de"
    state_db: str = "/var/lib/belegbote/state.db"
    size_floor_bytes: int = 8192


def load_config(environ: dict[str, str] | None = None) -> Config:
    """Build a Config from env vars, or SystemExit listing every missing required var.

    Strips spaces from GMAIL_APP_PASSWORD (Google displays it grouped, §4.2).
    """
    raise NotImplementedError


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse CLI args. Only --dry-run; no flag ever carries a secret (§9, §10)."""
    raise NotImplementedError


def run(config: Config, *, dry_run: bool) -> int:
    """Execute one full pass and return the process exit code (0 ok, 1 on any error).

    Per-item errors are collected, not raised, so one bad attachment never
    aborts the run or blocks its siblings (§7.2). The digest is emitted
    unconditionally before returning (§8, F10).
    """
    raise NotImplementedError


def main(argv: list[str] | None = None) -> int:
    """Console entry point (`belegbote` / `python3 -m belegbote`)."""
    raise NotImplementedError


if __name__ == "__main__":
    sys.exit(main())
