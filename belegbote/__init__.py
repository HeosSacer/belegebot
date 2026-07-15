"""belegbote — nightly courier from Gmail to DATEV Unternehmen online.

Stdlib-only by design (SPEC §13): imaplib, smtplib, email, sqlite3, hashlib.
This zero-runtime-dependency guarantee is a feature, not an accident — it is
why the thing will still run in 2031. See SPEC.md; §4 in particular is scar
tissue from production, not documentation. Do not "simplify" it without asking.
"""

__version__ = "0.1.0"
