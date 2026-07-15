# belegbote

Nightly courier that carries Belege from Gmail to DATEV Unternehmen online (DUO).
No OAuth, no runtime dependencies, no API contract — a systemd timer runs a
stdlib-only Python job that constructs a fresh mail per invoice and sends it to
DUO's Upload Mail address.

It moves bytes from an inbox to an inbox and keeps a record that it did. It does
**not** book anything, kontieren, or produce Buchungssätze. See [`SPEC.md`](SPEC.md)
for the full design and the load-bearing constraints (§4 is scar tissue, read it).

Status: **M1 scaffold.** Module structure, interfaces, tests, and deploy units are
in place; the implementations are stubs (`raise NotImplementedError`). See §5 of the
spec for the milestone plan.

## Why stdlib-only

`imaplib`, `smtplib`, `email`, `sqlite3`, `hashlib` cover the whole job. Zero runtime
dependencies is the point — it is why this will still run in 2031, and why neither
Gmail's IMAP quirks (`X-GM-RAW`) nor DATEV's MIME strictness pull in a library that
can rot. Every proposed runtime dependency needs a justification in the PR (SPEC §13).

## Development

Tooling is [uv](https://docs.astral.sh/uv/). uv is a dev/build tool only — it does
**not** appear at runtime, and the production host needs neither uv nor any installed
package.

```sh
uv sync                        # create the venv, install dev deps (pytest)
uv run pytest                  # run the test suite
uv run belegbote --dry-run     # once implemented: report actions, send nothing
```

The production host runs the system interpreter directly:

```sh
python3 -m belegbote --dry-run
```

## Security & this repo

**This is a public repo. No secret is ever committed** — not the Gmail App Password,
not the DATEV target address (a bearer capability, SPEC §9), not a real `List-ID`, not
live vendor mail. Secrets live only in `/etc/belegbote.env` (mode `0600`, root-owned),
which is git-ignored. Copy [`deploy/belegbote.env.example`](deploy/belegbote.env.example)
— it contains placeholders only.

The DATEV target address must be redacted from every log line and digest.

## DMARC status

The DUO whitelist is the only auth on this channel; at `p=none` it means approximately
nothing. Verify and record the result before go-live (SPEC §9):

```sh
dig +short TXT _dmarc.newgate.de
```

> **DMARC policy for `newgate.de`: _not yet verified_.** Fill this in before the first
> live run. Required: `p=quarantine` or `p=reject`.

## Setup order

Full detail in [SPEC.md §14](SPEC.md#14-setup-order-readme-should-carry-this).

1. Create `datev-bot@newgate.de` as a Workspace user. Enable 2SV. Generate an App Password.
2. Add the bot as a **member** of the `invoice@` group (Google Groups have no mailbox).
3. Confirm the `List-ID` header empirically ("Original anzeigen" on a real message).
4. In DUO: whitelist `datev-bot@newgate.de`, confirm via the verification mail, generate
   the Eingangsrechnungen target address.
5. Verify DMARC (above) and record it here.
6. Run `--dry-run`. Read the output. Then `--dry-run` again with `newer_than:7d` appended
   to `GMAIL_QUERY` — **the first production run must be a dry run**, or you blast years of
   `invoice@` history into DUO.
7. Install the unit + timer from `deploy/` and enable the timer.

## Deploy

```sh
sudo install -D -m0644 deploy/belegbote.service /etc/systemd/system/belegbote.service
sudo install -D -m0644 deploy/belegbote.timer   /etc/systemd/system/belegbote.timer
sudo cp deploy/belegbote.env.example /etc/belegbote.env
sudo chown root:root /etc/belegbote.env && sudo chmod 0600 /etc/belegbote.env
sudoedit /etc/belegbote.env            # fill in real values — never commit this file
sudo systemctl daemon-reload
sudo systemctl enable --now belegbote.timer
```

The digest mail arriving every night — even at zero activity — is the liveness signal.
Its **absence** is the alarm (SPEC §8).
