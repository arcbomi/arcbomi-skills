---
name: egov-kz
description: >-
  Sign in and sign documents on Kazakhstan's eGov.kz using headless Kalkan
  GOST-2015 (.p12), playwright-cli Firefox, and automatic iPhone ANCS 6-digit
  OTP capture. Use for eGov.kz login, ЭЦП/EDS signing, or eGov portal checks
  (not zakup.gov.kz).
---

# eGov.kz CLI

Run `egov-login` to sign in (or reuse an active session). It reads `/eGov` from KeePassXC, signs with Kalkan, captures the eGov Mobile push OTP over iPhone Bluetooth ANCS, and verifies the signed-in Firefox session.

```bash
egov-login
egov-login --manual-otp
egov-login --p12 "/path/to/key.p12" --session egov-login
```

## Defaults & Guardrails

- **Certificate:** `$EGOV_P12` or auto-detected single `$HOME/Downloads/*.p12` (override with `--p12`).
- **Session:** Headless Firefox `egov-login` (separate from procurement). Inspect with `playwright-cli -s=egov-login snapshot`.
- **Prerequisites:** Connect the KeePassXC USB key (`keepassxc.keyx`) and enable iPhone notification sharing; use `--manual-otp` for hidden terminal OTP entry.
- **Secrets:** Always fetch the certificate password from KeePassXC at runtime and pass only via `NCALAYER_PASS`. Never place it in args, files, or logs.

## Portal Navigation Notes

- **Homepage search (`egov.kz/kk`):** `SearchBar_INPUT` is `readonly`. Click it first to open the search dialog, then fill the modal input (`SearchModalSearch_FIELD`).
- **Direct URLs:** Open services directly via `https://egov.kz/kk/services/presale/<CODE>` (e.g. `P1902` for Stop Credit) or personal data via `https://my.egov.kz/#/profile`.
- **Digital Documents (`my.egov.kz/#/digidocs`):** Web view only lists family/children docs (`Отбасы`), not ID/passport photos (use eGov Mobile for those). Avoid `digi-doc-update` (hangs).

## Signing & Recovery

For non-login XML/CMS signing (`sign_xml.sh`, `ensure_ncalayer.sh`) and ANCS/Bluetooth troubleshooting, read [references/signing-and-troubleshooting.md](references/signing-and-troubleshooting.md).
