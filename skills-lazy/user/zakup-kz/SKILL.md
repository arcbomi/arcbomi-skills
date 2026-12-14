---
name: zakup-kz
description: >-
  End-to-end automation for Kazakhstan's government procurement portals
  (zakup.gov.kz and v3bl.goszakup.gov.kz) on Ubuntu Linux: headless Kalkan
  GOST-2015 (.p12) ЭЦП SSO sign-in via playwright-cli Firefox (zero
  computer-use), searching active tenders/lots, downloading and parsing
  Техническая спецификация (PDF/DOCX), and screening for vendor-locked or
  unprofitable red-flag tenders. Use this skill whenever the user asks to open
  or sign in to zakup.gov.kz or goszakup.gov.kz, search government tenders/lots,
  inspect technical specifications, or prepare a bid.
---

# zakup.gov.kz / Goszakup Automation (Zero `computer-use`)

This skill automates Kazakhstan's Unified Procurement Platform (**`https://zakup.gov.kz/`**, SSO at `https://zakup.gov.kz/sso`) and Goszakup Cabinet (**`https://v3bl.goszakup.gov.kz/`**) on Ubuntu Linux using `playwright-cli` Firefox and the headless Kalkan GOST-2015 signer from `egov-kz` (`~/.gemini/config/skills/egov-kz/scripts/sign_xml.sh`).

> **Note:** `zakup.sk.kz` is Samruk-Kazyna only. The main government procurement platform is **`https://zakup.gov.kz/`**, which also authenticates `https://v3bl.goszakup.gov.kz/`.

## Security Rule

- Always retrieve portal and `.p12` passwords from KeePassXC as described below. Never save them to disk, pass them as CLI arguments, or print them. Use a short-lived environment variable only when a headless signer requires it.

## KeePassXC Credential Retrieval

Always look up portal and certificate credentials in the user's KeePassXC database before sign-in or signing. Follow the KeePassXC skill's dynamic USB key-file lookup and search for the matching `zakup.gov.kz` or certificate entry. If the USB key file or matching entry is unavailable, ask the user to make it available.

- For the portal password, use `keepassxc-cli clip` for the matching portal entry, then paste from the clipboard into the focused password field. Do not put it in a `playwright-cli type` command or shell argument.
- For headless XML signing, retrieve the certificate password into a short-lived shell variable from `keepassxc-cli show --no-password -k "$KEYFILE" -s -a Password "$DB" "<entry>"`, export it as `NCALAYER_PASS` only for the signing command, then immediately unset it. Never print it.
- For native NCALayer dialogs, retrieve the matching certificate entry and use KeePassXC clipboard copy for direct paste into the password field. Let the user enter it if clipboard paste is unavailable.
- Never include secrets in tool output, logs, saved notes, API traces, or checkpoints.

## 1. Fast Headless ЭЦП Sign-In (`zakup.gov.kz/sso`)

1. **Open SSO & capture the dynamic `<auth-challenge>` XML**:
   - Open `https://zakup.gov.kz/sso` in `playwright-cli -s=egov` (`--browser=firefox --persistent`).
   - Inject a `window.WebSocket` shim for `wss://127.0.0.1:13579/` that emits `open` + `{ result: { version: '1.4' } }`, records `send(raw)`, and stores the socket handle (`window.__wsInst`).
   - Click **`Выбрать ЭЦП ключ`**. The page sends a `kz.gov.pki.knca.commonUtils` / `signXml` JSON request whose `args[2]` contains a one-time challenge:
     ```xml
     <auth-challenge><nonce>...</nonce><issued_at>...</issued_at><purpose>identify</purpose></auth-challenge>
     ```
2. **Sign and return the challenge XML**:
   - Sign `args[2]` using `egov-kz`'s headless signer:
     ```bash
     # Set and export NCALAYER_PASS using an authorized non-echoing input first.
     printf '%s' "$XML" | ~/.gemini/config/skills/egov-kz/scripts/sign_xml.sh "<PATH_TO_P12>"
     unset NCALAYER_PASS
     ```
   - Emit `{ code: "200", responseObject: signedXml }` back into `window.__wsInst` (note: unlike `egov.kz`, `zakup.gov.kz` uses `commonUtils.signXml`'s `{ code: "200", responseObject }` format).
3. **Complete the portal login form**:
   - Select the account type radio:
     - `input[type=radio][value=ENTREPRENEUR]` for **Индивидуальный предприниматель (ИП)**
     - `input[type=radio][value=INDIVIDUAL]` for **Физическое лицо**
   - Click the warning checkbox (`input[type=checkbox]`), which opens a warning modal — then click **`Ознакомлен`** to close the modal and check the box.
   - Enter the portal password in `input[name=password]` through the browser UI or a local in-memory input path, then click **`Войти`**. Keep the password out of Playwright CLI arguments, saved snippets, and logs.
   - Wait for redirect through `/sso/callback` into `https://zakup.gov.kz/home` (and authenticated `https://v3bl.goszakup.gov.kz/`).

> **Important Network Note:** Always turn off VPN / Cloudflare WARP before accessing `v3bl.goszakup.gov.kz` (it geo-blocks/drops non-KZ IPs, whereas `zakup.gov.kz` does not). Once logged into `zakup.gov.kz`, authenticate `v3bl.goszakup.gov.kz` in 1 step via `https://v3bl.goszakup.gov.kz/ru/user/sso_redirect`.

### Installing the Goszakup NCALayer Module (`NURSignBundle`) Headlessly

If `v3bl.goszakup.gov.kz` redirects to `/ru/sign_workaround/not_installed?type=2`:
1. Download the official signed module straight from `v3bl.goszakup.gov.kz` (URL listed in `~/.config/NCALayer/ncalayer.der`):
   ```bash
   curl -fSL "https://v3bl.goszakup.gov.kz/uploads/crypto/NURSignBundle-5.1.2.jar" -o ~/.config/NCALayer/bundles/NURSignBundle-5.1.2.jar
   ```
2. Restart NCALayer without `kill`:
   ```bash
   setsid -f env GDK_BACKEND=x11 DISPLAY="${DISPLAY:-:0}" /home/dm/NCALayer/jre8_ncalayer/bin/java -jar /home/dm/NCALayer/ncalayer.sh --restart >/tmp/ncalayer_restart.log 2>&1 </dev/null
   ```
3. Verify `(kz.ecc.NurSignBundle 5.1.2) successfully installed` in `~/.config/NCALayer/ncalayer.log`.

## 2. Searching Active Government Lots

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

## 3. Downloading & Parsing `Техническая спецификация`

- On **`v3bl.goszakup.gov.kz`** (fast, reliable for Открытый конкурс / Тендер):
  1. Fetch `/ru/announce/index/<ANN_ID>?tab=documents`.
  2. Find the `Техническая спецификация` row and extract `actionModalShowFiles(<annId>, <docId>)`.
  3. Fetch `/ru/announce/actionAjaxModalShowFiles/<annId>/<docId>` to get `/files/download_file/...` URLs.
  4. Download the PDF/DOCX via authenticated browser `fetch()` and parse with `pdftotext` (PDF) or Python `zipfile` + `word/document.xml` (DOCX).
- On **`zakup.gov.kz`** (for newer ЗЦП announcements):
  - Open `/announcement/<ID>`, click the **`Документация`** tab, click **`Перейти`** on the `Техническая спецификация` or `Проект договора` row, and click the **`BUTTON`** element inside `[role=dialog]` whose text contains `.pdf`/`.doc` (note: clicking the outer `<td>` will not trigger the download).
  - If a PDF is scanned (empty `pdftotext` output), read it visually with `read_file`.

## 4. Project Workspace Convention (`/home/dm/zakup/`)

Whenever the user decides to pursue or track a specific tender, create a dedicated folder under `/home/dm/zakup/`:
```
/home/dm/zakup/<announcement_id>_<short_slug>/
  ├── docs/        # Downloaded Техническая спецификация & Проект договора PDF/DOCX
  ├── memory.md    # Structured summary: lot/customer info, tech stack, exact deadlines, cost/profit math, recommended bid
  └── todo.md      # Actionable checklist from tariff/bid submission through handover & maintenance
```

- **Auto-update rule**: Automatically keep `memory.md`, `todo.md`, and this `SKILL.md` up to date after every milestone, payment, status change, or newly discovered portal behavior — **never wait for the user to ask**.
- **Autonomy rule**: Handle all technical steps (installing NCALayer modules, SSO sign-in, form filling, downloading specs) automatically; only pause to ask the user when explicit confirmation or a bank payment is required.

## 5. Pre-Bid Checklist & Red-Flag Screening

Before recommending or submitting a bid, always check:

1. **Account Tariff (`Оплата тарифа`, КНП/ТМК `859`)**:
   - Check `https://v3bl.goszakup.gov.kz/ru/electronic_wallet/paid_services` — 2026 rate (Order № 390, effective June 26, 2026) for up to 1M ₸ tier is **`3,677.20 ₸/year`** (incl. VAT).
   - After bank transfer settles into `Лицевой счет` (usually next business day), click `Оплатить услугу` → select tariff → open `Акт оказанных услуг` (`show_act/<id>`) → save approver → check agreement → click `Оплатить и подписать акт` (sign with ЭЦП).
2. **Procurement Method & Bid Security (`Обеспечение заявки`, КНП/ТМК `171`)**:
   - **ЗЦП (`Запрос ценовых предложений`)**: Lowest price wins; no prior experience barrier, **HOWEVER under the 2025/2026 Goszakup Law ЗЦП requires a 3% refundable bid security deposit** (`Обеспечение заявки`) from the electronic wallet (`Деньги с электронного кошелька`, topped up to the same ЦЭФ Halyk IBAN `KZ736010111000171681`, БИН `071140005693`, КБе `16`, **КНП/ТМК `171`**). After winning, `Проект договора` requires a **5% refundable performance security deposit** within 10 business days.
   - **Открытый конкурс / Тендер**: Check `?tab=documents` for mandatory **Обеспечение заявки** (typically 1% deposit via electronic wallet or bank guarantee), **Сведения о квалификации**, and **Соглашение об участии**.
3. **Vendor-Lock & Unprofitable Red Flags (warn the user immediately!)**:
   - References to a specific copyright certificate (`Свидетельство авторского права № ...`) or mandatory license renewal from an incumbent vendor (`продление лицензии у вендора`).
   - Prohibition on replacing the CMS (`Замена системы управления сайтом КАТЕГОРИЧЕСКИ запрещена`).
   - Unrealistic SLA / infrastructure demands for a tiny budget (e.g., 10-minute recovery SLA or dedicated KZ server + full-year 24/7 support + custom development for 150,000 ₸/year).
   - Failing to deliver after winning risks blacklisting in **РНУ** (`Реестр недобросовестных участников`) for 24 months.

## 6. Encrypting and submitting a price on Ubuntu

Verified on `zakup.gov.kz` on 2026-12-14 with Firefox, Ubuntu 26.04.1 x86-64, Wine 9.0 in an Ubuntu 24.04 Docker container, and Linux NCALayer on the host.

1. Verify the live announcement deadline, application, lot, and security. The Step 4 frontend reads the accepted CryptoSocket versions from `/api/v1/applications/price-offers/gamma-client-config`. Check the version list without logging the API key.
2. Download the combined Windows installer from an official Goszakup release notice. The [30 September 2026 release](https://old.goszakup.gov.kz/kz/news/view/1679) supplied CryptoSocket `1.0.13.2289` with TumarCSP `6.2.3.12`; the Gamma Technologies Authenticode signature verified. Check the current version list before reuse.
3. Enable i386 packages in an Ubuntu 24.04 container and install `wine`, `wine64`, `wine32:i386`, `xauth`, `x11-utils`, and `ca-certificates`. Run Wine as the desktop user with a writable dedicated prefix, a UTF-8 locale, and the user's X11 socket and authorization. Installing packages directly in a container can save the time needed to export a large build layer. Keep the e-signature key and passwords on the host.
4. Use the signed installer with `/SILENT /NORESTART /DIR=C:\TumarCSP` and an installer log. The shorter path avoided a documentation-file rename failure. If needed, start `C:\TumarCSP\lib\CryptoSocket.exe` from the same Wine prefix. The working install reported optional extension registration failures and a Wine fault in `tumsrv204.exe`. Verify through the portal. The vendor process bound to all interfaces under Docker host networking, so the working setup used a dedicated firewall rule limiting inbound TCP 6126 and 6127 to loopback.
5. Open the normal Step 4 price control. The portal negotiates `SetAPIKey`, `GetVersion`, and `EncryptOfferPrice` with CryptoSocket over `wss://127.0.0.1:6127/tumarcsp/` or `ws://127.0.0.1:6126/tumarcsp/`. Enter and confirm the exact authorized price promptly in Gamma's native dialog. On timeout, close the previous dialog and retry from the portal. Verify HTTP 200 from `/price-offers/encrypt` and `Цена зашифрована`.
6. Click `Подписать цены` to request CMS signing via host NCALayer on port 13579. Select the authorized local certificate and have the user enter the password directly. Simulated X11 password entry proved unreliable even when a local Kalkan keystore check validated the password for the selected file. If the user closes the prompt, re-trigger signing through the portal. Verify `/price-offers/sign-gamma` succeeded and `GET /api/v1/applications/{id}/price-offers` reports `has_encrypted_data: true` and `has_xml_sign: true` for the intended point. Avoid logging signed or encrypted payloads.
7. Check the date of the КГД/ЦУЛС tax, pension and social contribution debt statement early. Open `Налоговая задолженность` in the unified supplier profile, or `Профиль участника → Данные о налоговой задолженности` in the classic cabinet, and request updated data if the current statement predates the announcement. Wait for `Обработано` (unified) or `Обработан` (classic). A statement predating the announcement can cause HTTP 422 on Step 5 even after signing succeeds. [Official statement refresh instructions](https://wiki.goszakup.gov.kz/pages/viewpage.action?pageId=12551105)
8. On Step 5 verify the tender, lot, amount and declarations, then submit when authorized. If the confirmation remains in progress, check the persisted application status in a separate tab before retrying. Record the portal receipt and verify the status in the supplier's cabinet.

## 7. Low-token and repeatable procurement workflow

Use this workflow for tender preparation and submission so each pass has a small, verifiable output.

### Token-saving rules

- Read the project `memory.md` and `todo.md` first. If both contain a recent verified checkpoint, continue from it instead of rereading the entire tender history, skill, or documents.
- Keep a compact working record with announcement ID, lot ID, application ID, deadline and timezone, bid amount, guarantee state, current portal step, last verified status, blocker, and next action. Record a new timestamped checkpoint only when one of those changes.
- In Playwright, request only the current URL, visible status text, relevant button labels, or specific API response fields. Avoid full-page DOM dumps, repeated screenshots, and logging request headers, cookies, API keys, signatures, encrypted prices, or personal data.
- Batch independent read-only status checks. Keep UI actions, signing, and submission sequential. After an action, verify the resulting portal state before proceeding.
- During a live deadline, share concise status updates at meaningful checkpoints. Reserve detailed document analysis for the technical specification and contract clauses that affect eligibility, cost, delivery, or risk.

### Automation phases

1. **Prepare:** Create or open `/home/dm/zakup/<announcement>_<slug>/`. Record the source URL, announcement and lot IDs, deadline in local timezone, budget, method, required documents, deposit amount, and any qualification conditions in `memory.md`. Put unfinished actions in `todo.md`.
2. **Review:** Download only required tender documents. Extract PDF text with `pdftotext` and DOCX text from `word/document.xml`. Search extracted text for scope, delivery term, acceptance, payment, penalties, deposits, eligibility, vendor-specific requirements, and renewal/customization obligations. Read the relevant pages around each match. Use image/OCR review only for scanned or unreadable pages.
3. **Validate live portal state:** In the authenticated Playwright session, fetch announcement/application/lot status and deadline. Fetch only needed fields from API responses. Verify supplier identity and application ownership before any mutation.
4. **Prepare offer:** Confirm the user-approved amount, guarantee, and required statements. Check that the tax, pension and social-contribution statement is dated on or after announcement publication. Refresh it early if needed.
5. **Encrypt and sign:** Follow Section 6. Use the official CryptoSocket and the portal's regular signing controls. Never synthesize encryption/signature responses or bypass the accepted version check. Wait for the user's direct input in native certificate prompts when needed.
6. **Submit:** Verify the displayed announcement, lot, price, and declarations. Submit once through the portal UI. If a request remains in progress or times out, read persisted application status in a separate tab before retrying. Do not duplicate a publish request while the portal shows it pending.
7. **Verify and checkpoint:** Confirm the receipt time, application status, price encryption/signature flags, and any follow-up review state. Update `memory.md` and `todo.md` with observed results, not expected results.

### Compact checkpoint format

```text
Tender <announcement> | lot <lot> | application <application>
Deadline <YYYY-MM-DD HH:MM TZ> | amount <KZT>
Guarantee <state> | price <not entered/encrypted/signed>
Application <step and persisted status> | verified <timestamp>
Blocker <one short phrase or none> | next <one action>
```

Do not put passwords, API keys, cookies, certificate contents, or full signed/encrypted payloads in checkpoints.
