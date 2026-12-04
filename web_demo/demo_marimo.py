import marimo

app = marimo.App(width="medium")


@app.cell
def _():
    import io
    import re
    import marimo as mo
    import polars as pl
    return io, mo, pl, re


@app.cell
def _(mo):
    mo.md(
        """
        # 📄 InvoiceKnife Web Demo (100% In-Browser)
        Извлеките реквизиты и строки счета в CSV прямо в браузере.  
        *Нужен парсинг реальных многостраничных PDF и пакетная выгрузка в Excel?* 👉 **[All-Access Bundle ($49)](https://polar.sh/localknife)**
        """
    )
    return


@app.cell
def _(mo):
    sample = (
        "ООО ТехноСнаб | ИНН 7707083893\n"
        "Счет № ТС-2026/048 от 02.12.2026\n"
        "1; Ноутбук MacBook Air M3; 2; 1099.00; 2198.00\n"
        "2; Мышь Logitech MX Master 3S; 5; 89.50; 447.50\n"
        "Всего к оплате: 2690.50 USD"
    )
    txt = mo.ui.text_area(value=sample, label="Вставьте текст счета или строки с `;`:", full_width=True, rows=6)
    txt
    return (txt,)


@app.cell
def _(io, mo, pl, re, txt):
    raw = txt.value
    inv = re.search(r"№\s*([A-Za-zА-Яа-я0-9/_-]+)", raw)
    dt = re.search(r"\b(\d{2}\.\d{2}\.\d{4})\b", raw)
    tot = re.search(r"(?:Всего к оплате|Итого|Total)\s*[:\-]?\s*([\d\s.,]+)", raw, re.I)

    rows = []
    for line in raw.splitlines():
        if ";" in line:
            p = [x.strip() for x in line.split(";")]
            if len(p) >= 4:
                rows.append({"No": p[0], "Item": p[1], "Qty": p[2], "Price": p[3], "Sum": p[4] if len(p) > 4 else ""})

    df = pl.DataFrame(rows) if rows else pl.DataFrame()
    buf = io.BytesIO()
    if df.height > 0:
        df.write_csv(buf)

    mo.vstack([
        mo.md(
            f"**Счет:** `{inv.group(1) if inv else '—'}` | "
            f"**Дата:** `{dt.group(1) if dt else '—'}` | "
            f"**Итого:** `{tot.group(1).strip() if tot else '—'}`"
        ),
        mo.ui.table(df.to_dicts()) if df.height > 0 else mo.md("_Строки с `;` не найдены._"),
        mo.download(data=buf.getvalue(), filename="invoice_items.csv", label="⬇️ Скачать CSV") if df.height > 0 else mo.md(""),
    ])
    return
