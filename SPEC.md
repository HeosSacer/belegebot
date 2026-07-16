# belegbote — Implementation Spec

> Nightly courier that carries Belege from Gmail to DATEV Unternehmen online.
> No OAuth, no runtime dependencies, no API contract.

**Audience:** an implementing agent with repo write access. Read this whole document
before writing code. Most of it is constraints discovered the hard way; the parts that
look like arbitrary trivia are the parts that will cost you a day if you skip them.

---

## 1. Problem

Invoices arrive as email attachments. They must end up in DATEV Unternehmen online
(DUO) → Belege online, where a Steuerberater books them. Today this is a human
copy-pasting PDFs into a web UI. That is the entire problem.

**It is not an accounting problem.** belegbote does not book anything, does not
kontieren, does not touch SKR03/04, does not produce Buchungssätze. It moves bytes
from an inbox to an inbox and keeps a record that it did.

## 2. Non-goals

Enforce these. The failure mode of this project is scope creep into a bookkeeping suite.

- **No Buchungsstapel / EXTF generation.** If someone wants that, they want `pydatev`.
- **No DATEV REST API.** See §4.1 — deliberately rejected, not an oversight.
- **No portal crawling.** Invoices that arrive as "log in to view your invoice" links
  are out of scope. Flag them for a human; do not build a headless browser.
- **No web UI.** A nightly digest email is the interface.
- **No workflow engine.** No n8n, no Airflow, no Celery. A systemd timer runs a script.
- **No approval workflows.** DUO already has Belegfreigabe.
- **No multi-tenancy in M1.** One Mandant. Design so a second is possible; do not
  build it speculatively.

## 3. Architecture

```
Google Group invoice@newgate.de ─┐
                                 ├─→ datev-bot@ mailbox ─→ [belegbote] ─→ SMTP ─→ DUO Upload Mail
Google Group tools@newgate.de   ─┘         (IMAP)              │
                                                               ├─→ SQLite (sent ledger)
                                                               ├─→ Gmail label (datev-sent)
                                                               └─→ digest mail → human
```

Runs once nightly via systemd timer. Stateless transport plus a ledger. **DUO is the
record of record**; belegbote's SQLite is a dedup cache and audit trail, not a source
of truth. Losing the DB must be survivable (see §7.3).

## 4. Domain constraints

This section is the reason this document exists.

### 4.1 DATEV

**Upload Mail is the transport. The REST API is not.**
`accounting:documents` exists and works, but production access requires a partner
contract with a ~€1,500 setup fee plus mandatory consulting hours, and — decisively —
without a long-lived token every transfer needs interactive SmartLogin/SmartCard auth,
which is incompatible with an unattended nightly job. Upload Mail is free, included in
DUO, and requires no contract. Do not revisit this.

**Sender authorization is the entire auth model.** DUO whitelists sender addresses.
Mail from a non-whitelisted sender is rejected with `550 5.7.1 sender is not ...`.

**DATEV validates the envelope sender (`MAIL FROM`), not the `From:` header.**
This is why plain Gmail/Exchange auto-forwarding does not work: forwarding passes the
*original* vendor's address through as sender, and DUO blocks it. There is a second,
separate failure mode where forwarded mails are rejected with "kein Anhang gefunden"
even with a valid PDF under the size cap, because the forward re-wraps the MIME
structure. **Therefore: belegbote always constructs a fresh message and sends it via
authenticated SMTP as the whitelisted bot identity.** Never relay, never forward.

**Hard limits:**
- 20 MB per mail. Exceeding → reject. We send one document per mail, so this is
  per-document.
- 50 documents per mail. Irrelevant given one-per-mail, but do not "optimize" into
  batching — per-item failure isolation is worth more than the round trips.
- Duplicate filename + document type → `DCO01253 restapi.DuplicateFileFault`.
  Filenames must be unique. DATEV also recommends warning above 500 KB for
  performance, which we ignore but should not be surprised by.

**One target address per Belegtyp.** Eingangsrechnungen and Ausgangsrechnungen have
different addresses. M1 handles Eingangsrechnungen only.

**The inbound email itself is discarded by DUO** — only attachments survive. Do not
put meaning in the body.

### 4.2 Gmail / Google Workspace

**App Passwords still work; use them.** Google killed Less Secure Apps permanently,
but App Passwords are a distinct feature and remain supported for IMAP/SMTP. They
require 2SV on the account. This is the entire reason we can avoid OAuth: a static
16-char credential, no consent screen, no refresh token to expire mid-night, nothing
that dies after 7 days because the OAuth app sits in "Testing".

**Google Groups have no mailbox.** `invoice@` and `tools@` are distribution lists —
there is nothing to IMAP into. A licensed Workspace user (`datev-bot@newgate.de`) must
be a *member* of both groups. This costs a seat and is not optional.

**Use `X-GM-RAW` for search.** Gmail exposes its own search syntax over IMAP:
```python
imap.uid("SEARCH", None, "X-GM-RAW", '"list:invoice.newgate.de has:attachment -label:datev-sent"')
```
This is enormously better than IMAP's native search. `list:` filters by the `List-ID`
header the group stamps, which is how one mailbox serves both groups distinctly.

**Verify `List-ID` empirically before building on it.** Open "Original anzeigen" on one
message from each group and confirm the exact header value. Five minutes; otherwise you
debug a filter that silently matches zero.

**Hash attachment bytes, never the message.** Google rewrites headers per recipient, so
message-level hashes differ for identical invoices. If a vendor mails both groups, or
the bot and a human both receive it, byte-level hashing is what catches it.

**SMTP forces `From` to the authenticated user.** Convenient — it means the envelope
and header sender agree automatically, which is exactly what DUO wants.

### 4.3 GoBD

Not legal advice, but the process must be nachvollziehbar:

- **Never silently drop anything.** Anything not forwarded goes to a review queue with
  a recorded reason. "The model thought it wasn't an invoice" is a decision that must
  be visible and reversible.
- **Log what was decided and why.** For M2, persist the model's classification, its
  confidence, and the input it saw.
- **Preserve the original.** Label mails in Gmail; never delete or move them out of
  All Mail.
- **Belegbilder must be gut lesbar.** If a PDF is a garbage scan, that is a human's
  problem — forward it anyway, do not "improve" it.

### 4.4 E-Rechnung

Since 2025 B2B must be able to *receive* XRechnung/ZUGFeRD, and the share is climbing.
- **XRechnung** = bare `.xml`.
- **ZUGFeRD / Factur-X** = PDF with embedded XML (`factur-x.xml`, `zugferd-invoice.xml`).

Both carry structured data: Nettobetrag, Steuersatz, Rechnungsnummer, IBAN, supplier.
**When structured data is present, it is authoritative — do not invoke a model.** This
matters for M2: detecting ZUGFeRD is a cheap early exit from the expensive, fallible path.

## 5. Milestones

### M1 — Forwarder (no LLM)

Scope: `invoice@` only. Any message with a `.pdf`/`.xml` attachment above the size floor
gets forwarded. No classification.

Rationale: `invoice@` is a near-pure stream — someone deliberately sent an invoice there.
This eliminates the actual pain today with zero model risk. Ship it, run it a month, and
let the `datev-sent` label tell you what M2 actually needs instead of guessing.

A working prototype exists (`datev_forward.py`, stdlib-only, ~200 lines). Treat it as a
reference for the constraints above, not as a codebase to preserve. Rewriting it properly
with tests is expected.

**M1 is done when:** the human has not opened DUO's upload form in 30 days.

### M2 — Classification for `tools@`

`tools@` is the SaaS signup identity: security alerts, product announcements, password
resets, and the occasional real invoice. This is where a model earns its place — and the
job is **classification and routing**, not extraction.

- Structured-data path first (§4.4): ZUGFeRD/XRechnung → parse, skip the model.
- Otherwise: sender + subject + PDF text → `{is_beleg, confidence, supplier, date, amount, invoice_no}`.
- Different confidence thresholds per group. A Beleg arriving via `invoice.newgate.de`
  has a much higher prior than one via `tools.newgate.de`; do not run one blended call.
- Below threshold → review queue. Never silent-drop.
- The prompt is the product. Expect to iterate it against real vendor mail. Version it
  in-repo and record which version made each decision.

**Known gap, do not attempt to close:** a large share of `tools@` invoices are
"log in to view your invoice" links with no attachment. The model can flag them; it
cannot fetch them. Portal crawling is a non-goal (§2). If flagged-link volume dominates,
the honest answer is that GetMyInvoices does this and belegbote does not.

### M3 — Only if warranted

Ausgangsrechnungen (second Belegtyp), second Mandant, Prometheus metrics.
Do not start these while M1 is unproven.

## 6. Functional requirements

| ID | Requirement |
|----|-------------|
| F1 | Read via IMAP from `[Gmail]/All Mail` using `X-GM-RAW`, filtered by `List-ID` and excluding `-label:datev-sent`. |
| F2 | Extract `.pdf` and `.xml` attachments. Ignore everything else. |
| F3 | Drop attachments below a size floor (default 8 KB) — signature images, logos. |
| F4 | Reject attachments above 20 MB; report to review queue, never truncate or split. |
| F5 | SHA-256 the attachment bytes. Skip if the digest is in the ledger. |
| F6 | Rename to a collision-proof, human-skimmable name: `YYYY-MM-DD_<sender-domain>_<subject-stub>_<hash8>.<ext>`. |
| F7 | Send exactly one attachment per SMTP message, authenticated as the bot, to the Belegtyp target address. |
| F8 | Record in the ledger **after** a successful send (§7.1). |
| F9 | Apply the `datev-sent` Gmail label only when every attachment on that message succeeded. |
| F10 | Emit a digest mail on every run, including zero-activity runs (§8). |
| F11 | Exit non-zero on any error, so `OnFailure=` fires. |
| F12 | `--dry-run`: report intended actions, send nothing, write nothing, label nothing. |
| F13 | Messages with no usable attachment are left unlabelled and counted, not labelled and forgotten. |

## 7. Failure semantics

### 7.1 At-least-once, deliberately

Ledger write happens **after** the SMTP send. A crash in that window re-sends.
This is the correct trade: a duplicate in DUO is visible and a human deletes it in ten
seconds; a missed invoice is invisible and surfaces at Jahresabschluss or never. The
costs are asymmetric by orders of magnitude.

**Do not build two-phase commit to prevent an outcome that is already cheap.** If an
implementing agent proposes exactly-once machinery here, reject it.

### 7.2 Per-item isolation

One failed attachment must not abort the run or block its siblings. Collect errors,
continue, report all of them in the digest, exit non-zero.

### 7.3 Ledger loss

If SQLite is lost, `-label:datev-sent` alone still prevents re-sending anything already
processed. The two mechanisms are deliberately redundant — label survives DB loss,
ledger survives label mishaps. Neither is sufficient alone; both together are.

### 7.4 Silence is the enemy

Cron's signature failure is a job that dies in March and is discovered in October. Every
countermeasure in §8 exists for this and none are optional.

## 8. Observability

- **Nightly digest, unconditionally.** Subject line carries the counts and an `[ok]` /
  `[ERRORS]` marker. The mail arriving is the liveness signal; **its absence is the
  alarm.** Sending nothing on a zero-activity night defeats the entire mechanism.
- **Digest body:** what was sent, what was skipped and why, what errored, what landed
  in review.
- **systemd, not cron.** `Persistent=true` catches up after reboot — "always on"
  machines still reboot. journald replaces mail-to-root nobody reads. `OnFailure=`
  fires a notification unit. `StateDirectory=` handles the DB path and permissions.
- **M3:** Prometheus pushgateway `belegbote_last_success_timestamp`, alert if stale >36h.

## 9. Security

- **App password in `/etc/belegbote.env`, mode 0600, root-owned.** `EnvironmentFile=`
  in the unit. Never in the repo, never in argv (it lands in `ps`), never in the DB.
- **The DUO target address is a secret.** It is a bearer capability in address form.
  Env only. Never committed, never in a filter someone can screenshot, never in a log
  line. Obscurity is doing real work in this design; do not undermine it.
- **Redact the target address from all logs and digests.**
- **Verify DMARC on the sending domain before go-live.** The DUO whitelist is the only
  auth on this channel; at `p=none` it means approximately nothing, since anyone can
  claim to be `datev-bot@newgate.de`. `dig +short TXT _dmarc.newgate.de`. Document the
  result in the README. This is a prerequisite, not a nice-to-have.
- **Least privilege:** the bot is a member of the two groups and nothing else. It is
  emphatically not a human's account with a script attached — a Betriebsprüfung should
  see a service identity, not "the CTO's credentials ran the books."
- **This is a public repo.** No secret — app password, DATEV target, real List-ID,
  live vendor mail — is ever committed. `deploy/belegbote.env.example` carries
  placeholders only; the real env lives at `/etc/belegbote.env` and is git-ignored.

## 10. Configuration

Env only. No config file, no CLI flags for secrets.

| Var | Required | Notes |
|-----|----------|-------|
| `GMAIL_USER` | yes | `datev-bot@newgate.de` |
| `GMAIL_APP_PASSWORD` | yes | 16 chars; strip spaces defensively — Google displays it grouped |
| `DATEV_TARGET` | yes | DUO address for Eingangsrechnungen. Secret. |
| `DIGEST_TO` | yes | human recipient |
| `GMAIL_QUERY` | no | default `list:invoice.newgate.de` |
| `STATE_DB` | no | default `/var/lib/belegbote/state.db` |
| `SIZE_FLOOR_BYTES` | no | default 8192 |
| `LLM_API_KEY` | M2 | absent → M1 behaviour |

## 11. Data model

```sql
CREATE TABLE sent (
    sha256     TEXT PRIMARY KEY,   -- of attachment bytes, not the message
    filename   TEXT NOT NULL,      -- as sent to DATEV
    orig_name  TEXT,
    msg_uid    TEXT,
    list_id    TEXT,               -- which group it came via
    sender     TEXT,
    subject    TEXT,
    size_bytes INTEGER,
    sent_at    TEXT NOT NULL
);

CREATE TABLE review (                        -- M2; GoBD requires this be visible
    sha256      TEXT PRIMARY KEY,
    reason      TEXT NOT NULL,               -- too_big | not_beleg | low_confidence | error
    confidence  REAL,
    model_json  TEXT,                        -- full model output, audit trail
    prompt_ver  TEXT,
    seen_at     TEXT NOT NULL,
    resolved_at TEXT
);
```

## 12. Testing

The hard constraint: **you cannot iterate against production DUO.** Every test send
lands in the real Belege online and a human has to delete it.

- **Builder-driven unit tests.** `tests/conftest.py` composes messages in memory
  (`make_mail`, `pdf_part`, `xml_part`, `image_part`, `inline_pdf_part`) covering:
  plain PDF invoice, bare XRechnung XML, multi-attachment mail, mail with only a
  signature image, 25 MB attachment, umlauts and RFC 2047-encoded filenames and
  subjects, `Content-Disposition: inline` PDF. **No `.eml` files are committed** —
  the bytes only need to exercise MIME structure, not carry real data, and synthetic
  parts keep live vendor mail and PII out of a public repo by construction (§9). The
  25 MB case is built in memory and never enters git. Never commit live invoices.
  If a real vendor mail ever breaks extraction, sanitize that one and commit it as a
  regression fixture — fidelity earned by evidence, not bought speculatively.
- **No network in unit tests.** Fake the IMAP and SMTP boundaries. Everything
  interesting — extraction, filtering, hashing, naming, dedup — is pure and testable
  offline.
- **Staging:** point `DATEV_TARGET` at a human mailbox. Full pipeline, real Gmail, no
  DUO writes. This is where you confirm MIME structure survives.
- **First production run is `--dry-run`. Non-negotiable.** Otherwise you blast years of
  `invoice@` history into DUO. For the first live run, add `newer_than:7d` to
  `GMAIL_QUERY` and widen once it's proven.
- **Test the digest-on-zero path explicitly.** It is the liveness mechanism and it is
  the path that never runs during development.

## 13. Repo layout

```
belegbote/
├── README.md              # what it is, DMARC status, setup order
├── SPEC.md                # this file
├── pyproject.toml         # uv-managed; zero runtime deps
├── belegbote/
│   ├── __init__.py
│   ├── __main__.py        # `python3 -m belegbote` for the systemd unit
│   ├── cli.py             # arg parsing, orchestration, exit codes
│   ├── mailbox.py         # IMAP: search, fetch, label
│   ├── extract.py         # MIME → attachments; ZUGFeRD detection
│   ├── naming.py          # collision-proof filenames
│   ├── ledger.py          # SQLite
│   ├── sender.py          # SMTP → DUO
│   ├── digest.py          # nightly summary
│   └── classify.py        # M2 only; absent in M1
├── tests/
│   ├── conftest.py         # in-memory MIME builders (no committed .eml)
│   └── test_*.py
├── deploy/
│   ├── belegbote.service
│   ├── belegbote.timer
│   └── belegbote.env.example
└── pyproject.toml
```

**Runtime dependencies: zero for M1.** `imaplib`, `smtplib`, `email`, `sqlite3`,
`hashlib` are all stdlib. This is a feature — it is why the thing will still run in
2031. M2 may add an LLM client and a ZUGFeRD XML parser and nothing else. Every proposed
runtime dependency needs a justification in the PR.

**Tooling: uv.** The project is managed with [uv](https://docs.astral.sh/uv/) — it owns
the virtualenv, the lockfile, and dev-only dependencies (`pytest`). This does **not**
dilute the zero-dependency guarantee: uv is a build/dev/CI tool, not a runtime
dependency. `[project].dependencies` stays empty, and the production host runs
`python3 -m belegbote` against the system interpreter with neither uv nor any installed
package present (see `deploy/belegbote.service`). Dev commands: `uv sync`,
`uv run belegbote --dry-run`, `uv run pytest`.

## 14. Setup order (README should carry this)

1. Create `datev-bot@newgate.de` as a Workspace user. Enable 2SV. Generate an App
   Password.
2. Add the bot to the `invoice@` group. (M2: also `tools@`.)
3. Confirm the `List-ID` header empirically (§4.2).
4. In DUO: whitelist `datev-bot@newgate.de` as authorized sender, confirm via the
   verification mail, generate the Eingangsrechnungen target address.
5. Verify DMARC (§9).
6. `--dry-run`. Read the output. Then `--dry-run` again with `newer_than:7d`.
7. Enable the timer.

## 15. References

- DATEV Upload Mail — einrichten und konfigurieren: Dok. 1007550
- Digitale Belege per E-Mail senden: Dok. 1048780
- **Automatische Weiterleitung von E-Mails an DATEV Upload Mail: Dok. 1037960**
  — read this one; it is the source of the envelope-sender constraint
- Informationen für Systemadministratoren: Dok. 1008349
- DATEV Belegtransfer (alternative transport, not used): Dok. 1020025
- Google: Transition from less secure apps to OAuth — https://support.google.com/a/answer/14114704
  ("You will no longer use a password for access (with the exception of app passwords)")
- `alyf-de/erpnext_datev` — independent confirmation of the Upload Mail sender constraint
- `Fjanks/pydatev` — Belegtransfer/EXTF formats, if the transport ever changes
