# Non-Login Signing & Troubleshooting

## Document Signing (Non-Login XML)

For signing dynamic XML payloads on `egov.kz` (outside login):
- Read the `/eGov` password from KeePassXC into a short-lived shell variable and pipe XML to [sign_xml.sh](../scripts/sign_xml.sh):
  ```bash
  printf '%s' "$XML" | NCALAYER_PASS="$password" ~/.gemini/config/skills-lazy/kz-edu/egov-kz/scripts/sign_xml.sh "<PATH_TO_P12>"
  ```
- For portals requiring native `CMS`/`CAdES` signing, start NCALayer with [ensure_ncalayer.sh](../scripts/ensure_ncalayer.sh).

## Troubleshooting

- **Cold `/kk/identity/main` hangs on `Loader_MAIN`:** Always enter via `https://egov.kz/kk` → **Кіру** (`egov_trigger_login.sh` does this automatically).
- **`wait_egov_code.py` `DBusError: Rejected send message`:** Current session lacks the `ancs4linux` group; run via `pkexec` or log out and back in once.
- **No OTP notifications from iPhone:**
  - Check `bluetoothctl devices Connected` and `journalctl -u ancs4linux-observer -n 20 --no-pager`.
  - If the last log line is `True False True`, restart with `pkexec systemctl restart ancs4linux-observer`.
  - On iPhone, verify **Settings → Bluetooth → `ANCS-Linux` (or PC name) → Share System Notifications** is ON and Focus/DND is off.
- **Fastest manual fallback:** Run `egov-login --manual-otp`, or scan the QR code on `egov.kz` with **eGov Mobile**.
