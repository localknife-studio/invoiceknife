from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import polars as pl

INVOICE_NO_RE = re.compile(
    r"(?:Счет(?:\s+на\s+оплату)?|Invoice|Акт|УПД)\s*(?:№|#|No\.?)\s*([A-Za-zА-Яа-я0-9/_-]+)",
    re.IGNORECASE,
)
DATE_RE = re.compile(r"\b(\d{2}\.\d{2}\.\d{4}|\d{4}-\d{2}-\d{2}|\d{2}/\d{2}/\d{4})\b")
INN_RE = re.compile(r"(?:ИНН|INN)\s*[:№]?\s*(\d{10}|\d{12})\b", re.IGNORECASE)
TOTAL_RE = re.compile(
    r"(?:Всего\s+к\s+оплате|Итого(?:\s+с\s+НДС)?|Total(?:\s+Due)?|Amount\s+Due)\s*[:\-]?\s*"
    r"([\d\s\u00a0]+[.,]\d{2}|[\d\s\u00a0]+)\s*(руб\.?|RUB|USD|EUR|\$|€|₽)?",
    re.IGNORECASE,
)


def _clean_cell(val: Any) -> str:
    if val is None:
        return ""
    return re.sub(r"\s+", " ", str(val)).strip()


def _parse_amount(raw: str) -> float | None:
    cleaned = raw.replace("\u00a0", "").replace(" ", "").replace(",", ".")
    try:
        return round(float(cleaned), 2)
    except ValueError:
        return None


def extract_invoice_metadata(text: str) -> dict[str, Any]:
    """Извлекает номер, дату, ИНН, итоговую сумму и валюту из текста документа."""
    no_m = INVOICE_NO_RE.search(text)
    date_m = DATE_RE.search(text)
    inn_m = INN_RE.search(text)
    total_matches = TOTAL_RE.findall(text)

    total_val: float | None = None
    currency = ""
    if total_matches:
        raw_amt, raw_cur = total_matches[-1]
        total_val = _parse_amount(raw_amt)
        currency = (raw_cur or "").strip()

    return {
        "invoice_no": no_m.group(1) if no_m else "",
        "date": date_m.group(1) if date_m else "",
        "inn": inn_m.group(1) if inn_m else "",
        "total": total_val,
        "currency": currency,
    }


def extract_pdf_data(
    pdf_path: Path,
    max_pages: int | None = None,
) -> tuple[dict[str, Any], pl.DataFrame]:
    """
    Извлекает метаданные и объединенную таблицу позиций из одного PDF.
    Использует pdfplumber для таблиц и текста.
    """
    import pdfplumber

    full_text_parts: list[str] = []
    all_rows: list[dict[str, str]] = []
    total_pages = 0
    tables_count = 0

    with pdfplumber.open(pdf_path) as pdf:
        total_pages = len(pdf.pages)
        pages_to_scan = pdf.pages[:max_pages] if max_pages else pdf.pages
        for page_idx, page in enumerate(pages_to_scan, start=1):
            page_text = page.extract_text() or ""
            full_text_parts.append(page_text)

            raw_tables = page.extract_tables() or []
            for tbl in raw_tables:
                cleaned_tbl = [[_clean_cell(c) for c in row] for row in tbl if any(_clean_cell(c) for c in row)]
                if len(cleaned_tbl) < 2:
                    continue
                tables_count += 1
                headers = [h or f"col_{i+1}" for i, h in enumerate(cleaned_tbl[0])]
                # Обеспечиваем уникальность имен колонок
                seen: dict[str, int] = {}
                uniq_headers: list[str] = []
                for h in headers:
                    if h in seen:
                        seen[h] += 1
                        uniq_headers.append(f"{h}_{seen[h]}")
                    else:
                        seen[h] = 1
                        uniq_headers.append(h)

                for data_row in cleaned_tbl[1:]:
                    padded = data_row + [""] * max(0, len(uniq_headers) - len(data_row))
                    row_dict = {uniq_headers[i]: padded[i] for i in range(len(uniq_headers))}
                    row_dict["_source_file"] = pdf_path.name
                    row_dict["_page"] = str(page_idx)
                    all_rows.append(row_dict)

    meta = extract_invoice_metadata("\n".join(full_text_parts))
    meta["file"] = pdf_path.name
    meta["pages"] = total_pages
    meta["tables_found"] = tables_count

    if not all_rows:
        return meta, pl.DataFrame()

    all_keys: list[str] = []
    seen_keys: set[str] = set()
    for r in all_rows:
        for k in r:
            if k not in seen_keys:
                seen_keys.add(k)
                all_keys.append(k)

    normalized = [{k: r.get(k, "") for k in all_keys} for r in all_rows]
    return meta, pl.DataFrame(normalized)


def batch_extract_pdfs(
    pdf_paths: list[Path],
    max_pages_per_file: int | None = None,
) -> tuple[pl.DataFrame, pl.DataFrame]:
    """Пакетно разбирает несколько PDF в (summary_df, items_df)."""
    summaries: list[dict[str, Any]] = []
    item_frames: list[pl.DataFrame] = []

    for path in pdf_paths:
        meta, df = extract_pdf_data(path, max_pages=max_pages_per_file)
        summaries.append(meta)
        if df.height > 0:
            item_frames.append(df)

    summary_df = pl.DataFrame(summaries) if summaries else pl.DataFrame()
    items_df = pl.concat(item_frames, how="diagonal_relaxed") if item_frames else pl.DataFrame()
    return summary_df, items_df


def export_invoice_results(summary_df: pl.DataFrame, items_df: pl.DataFrame, out_path: Path) -> Path:
    """Экспортирует результаты в многостраничный Excel (.xlsx), CSV или JSONL."""
    ext = out_path.suffix.lower()
    if ext == ".xlsx":
        import xlsxwriter

        wb = xlsxwriter.Workbook(str(out_path))
        bold = wb.add_format({"bold": True, "bg_color": "#E2E8F0"})
        for sheet_name, df in [("Summary", summary_df), ("Line_Items", items_df)]:
            ws = wb.add_worksheet(sheet_name)
            if df.height == 0 and df.width == 0:
                continue
            for c_idx, col_name in enumerate(df.columns):
                ws.write(0, c_idx, col_name, bold)
            for r_idx, row in enumerate(df.iter_rows(), start=1):
                for c_idx, val in enumerate(row):
                    ws.write(r_idx, c_idx, "" if val is None else val)
        wb.close()
    elif ext in {".jsonl", ".ndjson"}:
        target = items_df if items_df.height > 0 else summary_df
        lines = [json.dumps(r, ensure_ascii=False) for r in target.to_dicts()]
        out_path.write_text("\n".join(lines), encoding="utf-8")
    else:
        target = items_df if items_df.height > 0 else summary_df
        with out_path.open("wb") as f:
            f.write(b"\xef\xbb\xbf")
            target.write_csv(f)
    return out_path


def generate_sample_invoice_text() -> str:
    """Генерирует текстовый пример счета для 1-Click демо."""
    return (
        "ООО «ТехноСнаб» | ИНН 7707083893\n"
        "Счет на оплату № ТС-2026/048 от 02.12.2026\n"
        "Позиции:\n"
        "1; Ноутбук MacBook Air 13 M3; 2 шт; 1099.00; 2198.00\n"
        "2; Мышь Logitech MX Master 3S; 5 шт; 89.50; 447.50\n"
        "3; Доставка и упаковка; 1 усл; 45.00; 45.00\n"
        "Всего к оплате: 2 690.50 USD"
    )


def parse_demo_invoice_text(text: str) -> tuple[dict[str, Any], list[dict[str, str]]]:
    """Разбирает текстовый счет с разделителями `;` или `|` для мгновенного демо."""
    meta = extract_invoice_metadata(text)
    rows: list[dict[str, str]] = []
    for line in text.splitlines():
        if ";" in line:
            parts = [p.strip() for p in line.split(";")]
            if len(parts) >= 4:
                rows.append({
                    "№": parts[0],
                    "Наименование": parts[1],
                    "Кол-во": parts[2],
                    "Цена": parts[3],
                    "Сумма": parts[4] if len(parts) > 4 else "",
                })
    return meta, rows
