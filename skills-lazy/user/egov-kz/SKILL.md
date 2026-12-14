---
name: egov-kz
description: >-
  Fast end-to-end sign-in and document signing for Kazakhstan's eGov.kz portal on
  Ubuntu Linux using headless Kalkan GOST-2015 (.p12) signing, playwright-cli
  Firefox, and automatic 6-digit OTP capture from the user's iPhone over
  Bluetooth LE (ancs4linux). Zero computer-use required. Use this skill whenever
  the user asks to sign in to eGov.kz, sign a document with ЭЦП/EDS/NCALayer, or
  read an eGov 6-digit confirmation code from their iPhone. (For zakup.gov.kz /
  goszakup.gov.kz procurement workflows, use the zakup-kz skill.)
---

# eGov.kz Fast Headless Sign-In (Zero `computer-use`!)

This skill automates logging into **egov.kz** on Ubuntu Linux in ~10 seconds with
**zero `computer-use` calls and zero NCALayer GUI dialogs**:

1. **Headless GOST-2015 XML Signing** ([SignXml.java](./scripts/SignXml.java) +
   [sign_xml.sh](./scripts/sign_xml.sh)): uses the official Kalkan JCE & XMLDSig
   JARs already installed by NCALayer (`/home/dm/.config/NCALayer/ncalayer-cache/`)
   and OpenJDK (`/usr/bin/java`) to sign `<login><client-type>PORTAL</client-type></login>`
   with the user's `.p12` key in ~2.5s.
2. **Playwright Firefox (`playwright-cli`)** ([egov_trigger_login.sh](./scripts/egov_trigger_login.sh)):
   opens `egov.kz`, injects a one-shot `WebSocket` shim for `wss://127.0.0.1:13579/`,
   clicks **ЭЦҚ**, delivers the signed XML in 50ms, and lands straight on
   `/kk/identity/code_input`.
3. **Automatic iPhone 6-digit OTP** ([wait_egov_code.py](./scripts/wait_egov_code.py)
   + [egov_submit_otp.sh](./scripts/egov_submit_otp.sh)): captures the 6-digit code
   over Bluetooth LE (`ancs4linux`) and types it via `playwright-cli type`.

## Security Rule

- Always retrieve the `.p12` password from KeePassXC as described below. Never save it to disk, pass it as a CLI argument, or print it. Use `NCALAYER_PASS` only as a short-lived environment variable for the signer.

## KeePassXC Credential Retrieval

Always retrieve the `.p12` password from the user's KeePassXC database before eGov sign-in or document signing. Follow the KeePassXC skill to locate the mounted USB key file dynamically and search for the certificate entry. If the key file or matching entry is unavailable, ask the user to make it available.

For headless signing, capture the password from `keepassxc-cli show --no-password -k "$KEYFILE" -s -a Password "$DB" "<entry>"` into a short-lived shell variable, export it as `NCALAYER_PASS` only while invoking the signer, then immediately unset it. Never place the password in a command argument, source file, log, or terminal output. For native NCALayer dialogs, use KeePassXC clipboard copy to paste directly into the password field. Ask the user to enter it only when clipboard paste is unavailable.

## Fast Sign-In Procedure (2 Commands, Zero `computer-use`)

### 1. Check `ancs4linux` & start the iPhone 6-digit OTP listener

Check `ancs4linux-observer` and group membership in one command:

```bash
journalctl -u ancs4linux-observer -n 5 --no-pager && \
(id -Gn | grep -qw ancs4linux && echo "HAS_ANCS_GROUP" || echo "NO_ANCS_GROUP")
```

Start the listener as a background task (`WaitMsBeforeAsync: 2000`,
`NotificationTimeoutSeconds: 110`) and wait until stderr logs `LISTENING`:

- **Normal (`HAS_ANCS_GROUP`):**
  ```bash
  ~/.gemini/config/skills/egov-kz/scripts/wait_egov_code.py --timeout 90
  ```
- **Fallback (`NO_ANCS_GROUP` — opens Ubuntu's GUI password prompt; never ask for sudo password in chat):**
  ```bash
  pkexec /home/dm/.gemini/config/skills/egov-kz/scripts/wait_egov_code.py --timeout 90
  ```
- **If `ancs4linux-observer` dropped BLE state (`True False True` in logs):**
  Restart only the service via `pkexec`, then run `wait_egov_code.py` normally (unprivileged if `HAS_ANCS_GROUP`):
  ```bash
  pkexec systemctl restart ancs4linux-observer && sleep 2
  ~/.gemini/config/skills/egov-kz/scripts/wait_egov_code.py --timeout 90
  ```

### 2. Trigger headless ЭЦҚ sign-in (~10s, zero GUI)

As soon as the listener logs `LISTENING`, run:

```bash
NCALAYER_PASS='<PASSWORD>' ~/.gemini/config/skills/egov-kz/scripts/egov_trigger_login.sh "<PATH_TO_P12>"
```

This signs `<login><client-type>PORTAL</client-type></login>` with Kalkan
GOST-2015, opens `egov.kz` in `playwright-cli -s=egov` (`--browser=firefox
--persistent`), clicks **Кіру → ЭЦҚ**, delivers the signed XML, and prints
`"READY_FOR_OTP"` once on `https://egov.kz/kk/identity/code_input`.

### 3. Submit the 6-digit OTP & verify login

As soon as `wait_egov_code.py` prints the 6-digit code (usually 3–5s after
`"READY_FOR_OTP"`), run:

```bash
~/.gemini/config/skills/egov-kz/scripts/egov_submit_otp.sh <6_DIGIT_CODE>
```

It focuses the first OTP `<input>`, types the 6 digits via `playwright-cli type`
(which triggers React's auto-advance and auto-submit), waits 3s, and prints the
logged-in URL and user name (e.g. `https://egov.kz/kk | ... Мұхат Д.`).

### Rules on OTP & Retries

- **Never click `SMS-кодты сұрату`** on `/kk/identity/code_input`. Always use the default eGov Mobile push notification OTP.
- **If OTP capture fails or times out**, retry the sign-in flow **from the beginning** (start a fresh `wait_egov_code.py` listener and re-run `egov_trigger_login.sh`, which automatically navigates back to `https://egov.kz/kk` if stuck on `/identity/`).

## Document Signing (Non-Login XML)

For signing arbitrary XML documents on `egov.kz` (where the XML payload is dynamic
rather than `<login><client-type>PORTAL</client-type></login>`):
- Use [sign_xml.sh](./scripts/sign_xml.sh) to sign any XML piped on stdin:
  ```bash
  printf '%s' "$XML" | NCALAYER_PASS='<PASSWORD>' ~/.gemini/config/skills/egov-kz/scripts/sign_xml.sh "<PATH_TO_P12>"
  ```
- Or start the native NCALayer daemon with [ensure_ncalayer.sh](./scripts/ensure_ncalayer.sh)
  if a portal requires NCALayer's native `CMS` / `CAdES` signing flow.

## Troubleshooting

- **`egov_trigger_login.sh` hangs on cold `/kk/identity/main`**: the script always
  navigates via `https://egov.kz/kk` → **Кіру** first (direct cold loads to
  `/kk/identity/main` hang on `Loader_MAIN`).
- **`wait_egov_code.py` gets `DBusError: Rejected send message`**: current desktop
  session hasn't picked up the `ancs4linux` group yet — run via `pkexec` or log
  out and back in once for passwordless runs.
- **No notifications from iPhone**:
  - Check `bluetoothctl devices Connected` and `journalctl -u ancs4linux-observer -n 20 --no-pager`.
  - If the last log line is `True False True`, restart `ancs4linux-observer`
    (`pkexec systemctl restart ancs4linux-observer`).
  - On iPhone, confirm **Settings → Bluetooth → `ANCS-Linux` (or PC name) → Share System Notifications** is **ON** and Focus/DND is off.
- **Fastest manual alternative**: scan the QR code on `egov.kz` using the
  **eGov Mobile** app on iPhone.
