"""Meta-tests for the MIME builders themselves (SPEC §12).

The builders replace committed .eml fixtures. If they produce the wrong MIME
shape, every extraction test below them is measuring nothing — so pin their
structure here.
"""

from email import message_from_bytes, policy

from conftest import (
    image_part,
    inline_pdf_part,
    make_mail,
    pdf_bytes,
    pdf_part,
    xml_part,
)


def test_pdf_bytes_look_like_a_pdf_and_honour_size():
    payload = pdf_bytes(9_000)
    assert payload.startswith(b"%PDF-")
    assert len(payload) == 9_000


def test_make_mail_with_one_pdf_is_multipart_with_one_attachment():
    msg = make_mail(parts=[pdf_part()])
    raw = msg.as_bytes()
    parsed = message_from_bytes(raw, policy=policy.default)
    assert parsed.get_content_type() == "multipart/mixed"
    names = [p.get_filename() for p in parsed.walk() if p.get_filename()]
    assert names == ["invoice.pdf"]


def test_make_mail_sets_headers():
    msg = make_mail(sender="Vendor <billing@vendor.example>", subject="Rechnung 7")
    assert msg["From"] == "Vendor <billing@vendor.example>"
    assert msg["Subject"] == "Rechnung 7"


def test_list_id_is_set_only_when_given():
    assert make_mail()["List-ID"] is None
    assert make_mail(list_id="<invoice.example.test>")["List-ID"] == "<invoice.example.test>"


def test_inline_part_keeps_inline_disposition():
    msg = make_mail(parts=[inline_pdf_part()])
    parsed = message_from_bytes(msg.as_bytes(), policy=policy.default)
    dispositions = {
        p.get_filename(): p.get_content_disposition()
        for p in parsed.walk()
        if p.get_filename()
    }
    assert dispositions == {"inline.pdf": "inline"}


def test_multiple_parts_all_present():
    msg = make_mail(parts=[pdf_part("a.pdf"), xml_part("b.xml"), image_part("c.png")])
    parsed = message_from_bytes(msg.as_bytes(), policy=policy.default)
    names = sorted(p.get_filename() for p in parsed.walk() if p.get_filename())
    assert names == ["a.pdf", "b.xml", "c.png"]
