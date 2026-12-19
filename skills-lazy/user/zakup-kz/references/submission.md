# Encrypt, sign, and submit a bid

## Before Step 4

Run `zakup preflight` first to verify CryptoSocket (`6126`/`6127`), NCALayer (`13579`), `.p12`, USB `keepassxc.keyx`, and the `egov` Playwright session in one call.

Check the date of the КГД/ЦУЛС tax, pension and social contribution debt statement early (`Налоговая задолженность` in `/cabinet/profile/myTaxdebts`, or `Профиль участника → Данные о налоговой задолженности` in the classic cabinet). Request updated data if the current statement predates the announcement open time and wait for `Обработано` (unified) or `Обработан` (classic). A stale statement causes HTTP 422 on Step 5 even after signing succeeds. [Official statement refresh instructions](https://wiki.goszakup.gov.kz/pages/viewpage.action?pageId=12551105)

Verify supplier ownership, application and lot IDs, the live deadline, authorized price, guarantee, and required declarations.

> **Electronic wallet caveat (Step 3):** Selecting `Деньги с электронного кошелька` marks `Оформлено` immediately *without* checking available balance. The portal checks and blocks funds asynchronously after Step 5 (`status_code: 125`, `Проверка заявки`). Always confirm the user has deposited at least the required guarantee amount (3% of lot budget) before relying on `Оформлено`.

## Steps 4 and 5

Run `zakup status <announcement_id> <application_id>` for an independent live status read (omit the `-1` suffix; add `--session <name>` if not `egov`). Direct `fetch('/api/v1/...')` from `page.evaluate` returns HTTP 401 without the SPA's Bearer token—use `zakup status` or the SPA UI instead.

1. **Step 4 — TumarCSP / CryptoSocket price encryption:**
   - Click `Ввести ценовое предложение`. The portal negotiates `SetAPIKey`, `GetVersion`, and `EncryptOfferPrice` with local CryptoSocket (`127.0.0.1:6126/6127`, running in Wine/Docker), opening a native `cryptosocket.exe` window (`452×274`, no AT-SPI tree).
   - `EncryptOfferPrice` has a short (~20–30s) timeout. Do **not** pause for mid-dialog screenshots; send one `computer-use:run_batch` targeting `wm_class: "cryptosocket.exe"`: click input `(280, 138)` → sleep 150ms → `type_text` exact authorized integer price → sleep 150ms → click `OK` `(275, 248)` (all `relative: true`).
   - On timeout, retry from the portal. Verify `Ценовое предложение зашифровано` / `Цена зашифрована`.
2. **Step 4 — NCALayer CMS signing:**
   - Click `Подписать цены` to open host NCALayer (`title: "NCALayer"`, `376×315`, JavaFX exposes only window chrome to AT-SPI).
   - Use the keyfile path from `zakup preflight` (which searches recursively under `/run/media/$USER` and `/media/$USER`) with `keepassxc-cli clip --no-password -k "$KEYFILE" "$DB" "/eGov" 20` in background.
   - Run `computer-use:run_batch` on `window_title: "NCALayer"` (`relative: true`): click password `(210, 245)` → `press_key` `Ctrl+v` → click `Ашу` `(138, 286)`. Once the window expands (`376×509`), verify the certificate owner and click `Қол қою` `(138, 478)`. Ask the user to enter the password directly if clipboard paste fails.
   - Verify `Ваше ценовое предложение успешно принято` (and never log encrypted or signed payloads).
3. **Step 5 — Review and submit:**
   - Check all three required declarations, click `Подать заявку`, then confirm `Да` inside `.ant-modal-wrap` (Ant Design v6 uses `.ant-modal-wrap`, not `.ant-modal-content`).
   - Verify `POST /api/v1/applications/{id}/publish` returns HTTP 200 (`Заявка успешно подана`, `status_code: 125`, `Проверка заявки`). If confirmation hangs, check persisted status via `zakup status` or `Мои заявки` before retrying.
   - Re-check until `Проверка заявки` transitions to `Подана` (or catch any wallet/tax rejection). Record the receipt time, persisted status, and follow-up in `memory.md` and `todo.md`.

## CryptoSocket on Ubuntu

Verified on `zakup.gov.kz` on 2026-12-14 with Firefox, Ubuntu 26.04.1 x86-64, Wine 9.0 in an Ubuntu 24.04 Docker container, and Linux NCALayer on the host.

1. Download the combined Windows installer from an official Goszakup release notice. The [30 September 2026 release](https://old.goszakup.gov.kz/kz/news/view/1679) supplied CryptoSocket `1.0.13.2289` with TumarCSP `6.2.3.12`; the Gamma Technologies Authenticode signature verified. Check the current version list before reuse.
2. Enable i386 packages in an Ubuntu 24.04 container and install `wine`, `wine64`, `wine32:i386`, `xauth`, `x11-utils`, and `ca-certificates`. Run Wine as the desktop user with a writable dedicated prefix, a UTF-8 locale, and the user's X11 socket and authorization. Installing packages directly in a container can save the time needed to export a large build layer. Keep the e-signature key and passwords on the host.
3. Use the signed installer with `/SILENT /NORESTART /DIR=C:\TumarCSP` and an installer log. The shorter path avoided a documentation-file rename failure. If needed, start `C:\TumarCSP\lib\CryptoSocket.exe` from the same Wine prefix. The working install reported optional extension registration failures and a Wine fault in `tumsrv204.exe`. Verify through the portal. The vendor process bound to all interfaces under Docker host networking, so the working setup used a dedicated firewall rule limiting inbound TCP 6126 and 6127 to loopback.
