# Test fixtures

Commit **sanitized** `.eml` files here — never live vendor invoices (SPEC §12).
Scrub real sender addresses, invoice numbers, amounts, and any PII before
committing. The bytes only need to exercise MIME structure, not carry real data.

Cases the unit tests expect (SPEC §12):

| File | What it exercises |
|------|-------------------|
| `plain_pdf.eml` | ordinary PDF invoice attachment |
| `zugferd_pdf.eml` | PDF with embedded factur-x.xml (§4.4 early exit) |
| `xrechnung_xml.eml` | bare `.xml` XRechnung |
| `multi_attachment.eml` | several attachments on one message (per-item isolation) |
| `signature_only.eml` | only a small inline signature image → nothing to send (F3, F13) |
| `oversize_25mb.eml` | attachment above the 20 MB cap → review queue (F4) |
| `encoded_filename.eml` | umlauts + RFC 2047-encoded filename & subject (F6, naming) |
| `inline_pdf.eml` | `Content-Disposition: inline` PDF (still extracted, F2) |

No network in unit tests — fake the IMAP/SMTP boundaries. Everything
interesting (extraction, filtering, hashing, naming, dedup) is pure (§12).
