# Find and review procurement lots

## Active government lots

- Run `zakup find` first. It searches open government website lots, adds website matches filed under general information-system support, excludes archived lots, and sorts Almaty and RFQ first. It returns up to five results by default. Pass quoted keywords for a custom search and use `--limit` to see more. Use `zakup search 'сайт'` to open the portal search as a fallback.
- **Unified platform search (recommended — newest first across all 5 platforms, accurate live statuses)**:
  ```
  https://zakup.gov.kz/home/lots?limit=20&q=<QUERY>&system_id__in=1__2__3__6__7
  ```
- **Goszakup Cabinet search (`Наименование или описание лота`, `#in_name`)**:
  ```
  https://v3bl.goszakup.gov.kz/ru/search/lots?filter[name]=<QUERY>&filter[status][]=210&filter[status][]=220&filter[status][]=240&smb=
  ```
  - Active status codes: `210` (`Опубликован`), `220` (`Опубликован (прием заявок)`), `240` (`Опубликован (прием ценовых предложений)`).
  - Note: `v3bl.goszakup.gov.kz` sometimes lags on ЗЦП status updates; cross-check deadlines and statuses on `zakup.gov.kz/home/lots`.
- **Useful ЕНС ТРУ keywords for IT / website tenders**:
  - `сайт` (broadest — catches both development and maintenance)
  - `Работы по разработке/созданию сайтов` (new website builds; usually ЗЦП with 2-business-day windows)
  - `Услуги по технической поддержке сайтов` (maintenance, sometimes includes full redesigns)

## Declined lots

- Check `~/zakup/giveup/` against the announcement and lot numbers before recommending a lot. A closed or unsuitable lot belongs here only once the user declines it.
- Update the existing record or create one Markdown file per announcement and lot. Record the date declined, identifiers, official link, budget, deadline with timezone, and useful findings. Attribute reasons to the user only if stated. Keep any existing tender files linked from the record.

## Tender brief

Treat "find a zakup" and equivalent requests as a request for a detailed, bid-ready assessment. Read the technical specification and draft contract for the strongest lead before the first answer. If the portal omits a document or fact, say what remains unverified.

Run `zakup brief <lot>` for public details, the bid-security flag, and lot-specific document URLs. Use `zakup brief <lot> --text spec` or `--text contract` to read text locally. Pipe to `rg` for targeted excerpts when checking a single clause. DOCX uses Python, PDF requires `pdftotext`. If an attachment is missing, scanned, or unavailable, use the portal documents tab.

- Lead with the buyer, announcement and lot numbers, budget, procurement method, live status, and exact Almaty deadline. Link the official announcement, specification, and draft contract.
- Summarize the deliverables, service period and location, remote or onsite terms, platform and dependencies, response and resolution times, weekend coverage, and work limits.
- Explain who pays for hosting, domains, licenses, and other direct costs. Identify eligibility, required evidence, vendor restrictions, and required bid and performance security when verified.
- Explain acceptance, payment timing and frequency, advance terms, and penalties when specified. Distinguish payment deadlines after acceptance from an actual payment schedule. Give a fit assessment and the unresolved facts that materially affect a decision or price.

## Technical specifications and contract drafts

- On **`v3bl.goszakup.gov.kz`** (fast, reliable for Открытый конкурс / Тендер):
  1. Fetch `/ru/announce/index/<ANN_ID>?tab=documents`.
  2. Find the `Техническая спецификация` row and extract `actionModalShowFiles(<annId>, <docId>)`.
  3. Fetch `/ru/announce/actionAjaxModalShowFiles/<annId>/<docId>` to get `/files/download_file/...` URLs.
  4. Download the PDF/DOCX via authenticated browser `fetch()` and parse with `pdftotext` (PDF) or Python `zipfile` + `word/document.xml` (DOCX).
- On **`zakup.gov.kz`** (for newer ЗЦП announcements):
  - Follow the announcement link from unified lot search. In **`Документация`**, click **`Перейти`** on the `Техническая спецификация` or `Проект договора` row, then click the file button in the dialog.
  - If a PDF is scanned (empty `pdftotext` output), render the relevant pages or use OCR.

## Award verification

- Run `zakup results <full_lot_number>` and open the returned URL for the result document. The unified search resolves the public announcement ID, which can differ from the ID in the supplier cabinet. The command reports winners for the exact lot and counts protocols and contracts across the announcement.
- If the API is unavailable, search `/home/lots?q=<lot_number>` and follow the exact lot's announcement link. Check `Информация о победителях`, `Протоколы`, and `Договоры`. Verify the named supplier against the results protocol for the lot. Record empty winner fields as **award unconfirmed**, even when the lot says `Закупка состоялась` or the application says `Завершена`.
- Under Kazakhstan Finance Ministry Order No. 687, paragraphs 419 and 428, the portal automatically compares bids after the RFQ deadline and publishes the protocol after it determines the result. These provisions specify no fixed number of hours or business days. Check the [current procurement rules](https://old.adilet.zan.kz/rus/docs/V2400035238) when giving timing advice.

## Pre-bid review

- Check the current tariff in the [paid services cabinet](https://v3bl.goszakup.gov.kz/ru/electronic_wallet/paid_services). When an authorized payment has settled, open `Оплатить услугу`, select the tariff, complete `Акт оказанных услуг`, and use `Оплатить и подписать акт`.
- Check the announcement and contract for bid and performance security, eligibility, and required forms. For ЗЦП, check the electronic wallet and required guarantee. For Открытый конкурс or Тендер, review `Обеспечение заявки`, `Сведения о квалификации`, and `Соглашение об участии`. Verify any rates, dates, and transfer details in the live portal before payment.
- Extract and review the terms that affect scope, delivery, acceptance, payment, penalties, deposits, eligibility, renewal, and customization. Flag incumbent-only licenses, mandatory CMS retention, and SLA or infrastructure costs incompatible with the budget.
