from __future__ import annotations

import argparse
import sys
import tempfile
from pathlib import Path

import polars as pl
from nicegui import events, run, ui

from invoiceknife.core import (
    batch_extract_pdfs,
    export_invoice_results,
    extract_pdf_data,
    generate_sample_invoice_text,
    parse_demo_invoice_text,
)
from invoiceknife.license import activate_license_key, is_pro_unlocked

WORK_DIR = Path(tempfile.gettempdir()) / "invoiceknife_work"
WORK_DIR.mkdir(parents=True, exist_ok=True)
FREE_PAGE_LIMIT = 5


def build_ui() -> None:
    ui.dark_mode().enable()
    state: dict = {
        "pro": is_pro_unlocked(),
        "summary_df": pl.DataFrame(),
        "items_df": pl.DataFrame(),
        "batch_files": [],
    }

    with ui.dialog() as license_dialog, ui.card().classes("w-96 p-6"):
        ui.label("Активация InvoiceKnife Pro").classes("text-lg font-bold")
        ui.label("Снимает лимит 5 страниц на PDF и открывает пакетный разбор десятков счетов в один Excel.").classes(
            "text-xs text-slate-400 mb-2"
        )
        key_input = ui.input("Ключ InvoiceKnife Pro или Bundle ($49)").classes("w-full")

        def on_activate() -> None:
            ok, msg = activate_license_key(key_input.value or "")
            ui.notify(msg, type="positive" if ok else "negative")
            if ok:
                state["pro"] = True
                badge.set_text("PRO / BUNDLE")
                badge.props("color=positive")
                license_dialog.close()

        with ui.row().classes("w-full justify-between mt-4"):
            ui.link("Купить Bundle ($49)", "https://polar.sh/localknife", new_tab=True).classes(
                "text-sm text-sky-400 self-center"
            )
            ui.button("Активировать", on_click=on_activate)

    with ui.header().classes("items-center justify-between px-6 py-3 bg-slate-900 border-b border-slate-800"):
        with ui.row().classes("items-center gap-3"):
            ui.icon("receipt_long", size="28px").classes("text-indigo-400")
            ui.label("InvoiceKnife").classes("text-xl font-bold")
            ui.label("Offline PDF & Statement Extractor").classes("text-xs text-slate-400")
        with ui.row().classes("items-center gap-3"):
            badge = ui.badge("PRO / BUNDLE" if state["pro"] else "FREE (≤5 pages)", color="positive" if state["pro"] else "warning")
            ui.button("Pro Ключ", icon="vpn_key", on_click=license_dialog.open).props("outline size=sm")

    with ui.tabs().classes("w-full bg-slate-900/50") as tabs:
        tab_single = ui.tab("Разбор 1 PDF / Демо", icon="picture_as_pdf")
        tab_batch = ui.tab("Пакет PDF -> Excel (Pro)", icon="folder_copy")

    with ui.tab_panels(tabs, value=tab_single).classes("w-full max-w-6xl mx-auto p-6"):
        # ==================== ВКЛАДКА 1: 1 PDF / ДЕМО ====================
        with ui.tab_panel(tab_single):
            meta_lbl = ui.label("Загрузите PDF-счет, накладную или выписку").classes("text-sm text-slate-300 mb-2")
            with ui.row().classes("w-full gap-3 mb-3"):
                with ui.card().classes("flex-1 p-3 bg-slate-900 border border-slate-800"):
                    ui.label("Документов").classes("text-xs text-slate-400")
                    ik_kpi_docs = ui.label("0").classes("text-xl font-bold text-indigo-400")
                with ui.card().classes("flex-1 p-3 bg-slate-900 border border-slate-800"):
                    ui.label("Строк позиций").classes("text-xs text-slate-400")
                    ik_kpi_items = ui.label("0").classes("text-xl font-bold text-slate-200")
                with ui.card().classes("flex-1 p-3 bg-slate-900 border border-slate-800"):
                    ui.label("Общая сумма").classes("text-xs text-slate-400")
                    ik_kpi_total = ui.label("0.00").classes("text-xl font-bold text-emerald-400")
            preview_box = ui.column().classes("w-full mt-4")

            def render_tables(summary_df: pl.DataFrame, items_df: pl.DataFrame) -> None:
                ik_kpi_docs.set_text(f"{summary_df.height:,}")
                ik_kpi_items.set_text(f"{items_df.height:,}")
                if summary_df.height > 0 and "total" in summary_df.columns:
                    tot_sum = sum(float(x) for x in summary_df["total"].to_list() if x is not None)
                    ik_kpi_total.set_text(f"{tot_sum:,.2f}")
                preview_box.clear()
                with preview_box:
                    if summary_df.height > 0:
                        ui.label("Реквизиты документов:").classes("text-xs text-slate-400")
                        scols = [{"name": c, "label": c, "field": c} for c in summary_df.columns]
                        ui.table(columns=scols, rows=summary_df.to_dicts()).classes("w-full mb-4").props("dense flat bordered")
                    if items_df.height > 0:
                        ui.label(f"Извлеченные строки ({items_df.height:,}):").classes("text-xs text-slate-400")
                        icols = [{"name": c, "label": c, "field": c} for c in items_df.columns[:12]]
                        ui.table(columns=icols, rows=items_df.head(25).to_dicts()).classes("w-full").props("dense flat bordered")

            async def load_demo() -> None:
                meta, rows = parse_demo_invoice_text(generate_sample_invoice_text())
                meta["file"] = "demo_invoice.pdf"
                meta["pages"] = 1
                meta["tables_found"] = 1
                state["summary_df"] = pl.DataFrame([meta])
                state["items_df"] = pl.DataFrame(rows)
                meta_lbl.set_text(
                    f"Демо-счет № {meta['invoice_no']} | Дата: {meta['date']} | ИНН: {meta['inn']} | Итого: {meta['total']} {meta['currency']}"
                )
                render_tables(state["summary_df"], state["items_df"])
                ui.notify("Загружен тестовый счет!", type="positive")

            ui.button("Загрузить демо-счет (1 клик)", icon="science", on_click=load_demo).props("outline size=sm color=accent").classes("mb-3")

            async def on_single_upload(e: events.UploadEventArguments) -> None:
                dest = WORK_DIR / e.file.name
                await e.file.save(dest)
                limit = None if state["pro"] else FREE_PAGE_LIMIT
                meta, items_df = await run.io_bound(extract_pdf_data, dest, limit)
                summary_df = pl.DataFrame([meta])
                state["summary_df"] = summary_df
                state["items_df"] = items_df
                meta_lbl.set_text(
                    f"Файл: {e.file.name} | Страниц: {meta['pages']} | Таблиц: {meta['tables_found']} | Итого: {meta.get('total') or '—'}"
                )
                render_tables(summary_df, items_df)

            ui.upload(
                label="Перетащите PDF-файл",
                auto_upload=True,
                on_upload=on_single_upload,
            ).props('accept=".pdf"').classes("w-full mb-4")

            with ui.row().classes("items-end gap-4"):
                out_fmt = ui.select(["xlsx", "csv", "jsonl"], value="xlsx", label="Формат экспорта").classes("w-48")

                async def do_export() -> None:
                    if state["summary_df"].height == 0 and state["items_df"].height == 0:
                        ui.notify("Сначала загрузите PDF или демо-счет!", type="warning")
                        return
                    out_path = WORK_DIR / f"invoices_extracted.{out_fmt.value}"
                    await run.io_bound(export_invoice_results, state["summary_df"], state["items_df"], out_path)
                    ui.notify("Файл готов!", type="positive")
                    ui.download(out_path)

                ui.button("Скачать результат", icon="download", on_click=do_export)

        # ==================== ВКЛАДКА 2: ПАКЕТ PDF ====================
        with ui.tab_panel(tab_batch):
            ui.label("Загрузите пачку PDF-счетов и получите общий реестр Summary + Line_Items в одном Excel").classes("text-sm text-slate-300 mb-3")
            batch_lbl = ui.label("PDF в очереди: 0").classes("text-xs text-slate-400 mb-2")

            async def on_batch_upload(e: events.UploadEventArguments) -> None:
                dest = WORK_DIR / f"batch_{e.file.name}"
                await e.file.save(dest)
                state["batch_files"].append(dest)
                batch_lbl.set_text(f"PDF в очереди: {len(state['batch_files'])}")

            ui.upload(
                label="Выберите несколько PDF-файлов",
                multiple=True,
                auto_upload=True,
                on_upload=on_batch_upload,
            ).props('accept=".pdf"').classes("w-full mb-4")

            async def run_batch() -> None:
                if not state["pro"]:
                    ui.notify("Пакетный разбор PDF доступен в Pro / Bundle!", type="warning")
                    license_dialog.open()
                    return
                if not state["batch_files"]:
                    ui.notify("Загрузите PDF-файлы!", type="warning")
                    return
                summary_df, items_df = await run.io_bound(batch_extract_pdfs, state["batch_files"], None)
                state["summary_df"] = summary_df
                state["items_df"] = items_df
                out_path = WORK_DIR / "batch_invoices.xlsx"
                await run.io_bound(export_invoice_results, summary_df, items_df, out_path)
                render_tables(summary_df, items_df)
                ui.notify(f"Обработано PDF: {summary_df.height} | Строк позиций: {items_df.height}", type="positive")
                ui.download(out_path)

            with ui.row().classes("gap-3"):
                ui.button("Разобрать всё в Excel (Pro)", icon="bolt", on_click=run_batch)
                ui.button(
                    "Очистить список",
                    on_click=lambda: (state["batch_files"].clear(), batch_lbl.set_text("PDF в очереди: 0")),
                ).props("outline")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--native", action="store_true")
    parser.add_argument("--web", action="store_true")
    args, _ = parser.parse_known_args()
    use_native = (args.native or getattr(sys, "frozen", False)) and not args.web

    build_ui()
    ui.run(
        title="InvoiceKnife — Offline PDF Extractor",
        native=use_native,
        window_size=(1240, 840) if use_native else None,
        reload=False,
    )


if __name__ in {"__main__", "__mp_main__"}:
    main()
