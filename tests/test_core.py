from __future__ import annotations

from invoiceknife.core import extract_invoice_metadata, generate_sample_invoice_text, parse_demo_invoice_text


def test_extract_metadata_and_demo_rows() -> None:
    raw = generate_sample_invoice_text()
    meta = extract_invoice_metadata(raw)
    assert meta["invoice_no"] == "ТС-2026/048"
    assert meta["date"] == "02.12.2026"
    assert meta["inn"] == "7707083893"
    assert meta["total"] == 2690.50
    assert meta["currency"] == "USD"

    _, rows = parse_demo_invoice_text(raw)
    assert len(rows) == 3
    assert rows[0]["Наименование"] == "Ноутбук MacBook Air 13 M3"
