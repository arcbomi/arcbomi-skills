# Zakup sign-in on Ubuntu

Reuse the authenticated `playwright-cli -s=egov` session when its supplier identity matches. Goszakup uses `zakup.gov.kz` and `v3bl.goszakup.gov.kz`. Samruk-Kazyna uses `zakup.sk.kz`.

## CLI sign-in

Run `zakup login` when the session needs sign-in. It uses `/eGov` for the
certificate password and `/zakup` for the portal password. The default
certificate is `~/Downloads/dauren .p12` and the account type is ИП. Run
`zakup login --help` for session, certificate, entry, and account overrides.
The command uses the active tab for SSO and verifies arrival at `/home`.
To verify bid access, run `zakup status <announcement_id> <application_id>`.

The CLI passes the portal password and signed XML to Playwright through an
anonymous Linux memory file. The signer receives its password through a
short-lived environment variable. Use the manual steps below for recovery.

## Credentials

Always look up portal and certificate credentials in the user's KeePassXC database before sign-in or signing. Follow the KeePassXC skill's dynamic USB key-file lookup and search for the matching `zakup.gov.kz` or certificate entry. If the USB key file or matching entry is unavailable, ask the user to make it available.

- For the portal password, use `keepassxc-cli clip` for the matching portal entry, then paste from the clipboard into the focused password field. Do not put it in a `playwright-cli type` command or shell argument.
- For headless XML signing, retrieve the certificate password into a short-lived shell variable from `keepassxc-cli show --no-password -k "$KEYFILE" -s -a Password "$DB" "<entry>"`, export it as `NCALAYER_PASS` only for the signing command, then immediately unset it. Never print it.
- For native NCALayer dialogs, retrieve the matching certificate entry and use KeePassXC clipboard copy for direct paste into the password field. Let the user enter it if clipboard paste is unavailable.
- Never include secrets in tool output, logs, saved notes, API traces, or checkpoints.

## ЭЦП SSO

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
     printf '%s' "$XML" | ~/.gemini/config/skills-lazy/user/egov-kz/scripts/sign_xml.sh "<PATH_TO_P12>"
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

> **Important Network Note:** If the classic cabinet fails to load over VPN or Cloudflare WARP, check access from the usual Kazakhstan connection. Once logged into `zakup.gov.kz`, authenticate `v3bl.goszakup.gov.kz` in 1 step via `https://v3bl.goszakup.gov.kz/ru/user/sso_redirect`.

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
