<div align="center">

# 📄 InvoiceKnife
### Local-First PDF Invoice, Receipt & Bank Statement Extractor to Excel/CSV.

[![Try Web Demo](https://img.shields.io/badge/Web_Demo-Try_Free_in_Browser-6366f1?style=for-the-badge)](https://localknife-studio.github.io/invoiceknife/)
[![Download Desktop](https://img.shields.io/badge/Desktop_Pro-Windows_&_macOS-0ea5e9?style=for-the-badge)](https://polar.sh/localknife)
[![Zero Cloud](https://img.shields.io/badge/Privacy-100%25_Offline-10b981?style=for-the-badge)](#)

**Tired of uploading sensitive invoices and bank statements to online PDF converters?**  
InvoiceKnife extracts tables, totals, dates, and tax IDs from PDFs locally in seconds — zero cloud uploads.

</div>

---

## ⚡ Что умеет InvoiceKnife

* **📊 Извлечение таблиц из PDF (`pdfplumber` + `PyMuPDF`):** Вытаскивает товарные позиции из счетов, УПД, накладных и банковских выписок в чистый `.xlsx` или `.csv`.
* **🔎 Авто-парсинг реквизитов:** Находит номер счета, дату, ИНН, валюту и итоговую сумму документа (`Итого` / `Total` / `Всего к оплате`).
* **📂 Пакетная обработка папок PDF (Pro):** Загрузите десятки счетов разом и получите единый Excel-файл с двумя листами: **Summary** (реестр счетов) и **Line_Items** (все позиции).
* **🔒 100% Приватность:** Финансовые документы и банковские выписки никогда не покидают ваш компьютер.

---

## 🆓 Free vs 💎 Pro Desktop

| Возможность | Free (Web Demo / Open Core) | Pro / Bundle ($19 / $49) |
| :--- | :---: | :---: |
| Парсинг реквизитов и строк в браузере (WASM) | ✅ | ✅ |
| Разбор 1 PDF-файла (до 5 страниц) в Excel / CSV | ✅ | ✅ **Безлимит страниц** |
| Пакетная обработка десятков PDF в один реестр Excel | ❌ | ✅ **Полный доступ** |
| Лицензия на 3 устройства + единый ключ Bundle ($49) | — | ✅ |

👉 **[Попробовать бесплатно в браузере](https://localknife-studio.github.io/invoiceknife/)** | 👉 **[Купить Pro / Bundle](https://polar.sh/localknife)**

---

## 🛠️ Запуск из исходников (для разработчиков)

```bash
git clone https://github.com/localknife-studio/invoiceknife.git
cd invoiceknife
uv sync

# Запуск как Web-интерфейс:
uv run invoiceknife

# Запуск как нативное Desktop-окно:
uv run invoiceknife --native
```
