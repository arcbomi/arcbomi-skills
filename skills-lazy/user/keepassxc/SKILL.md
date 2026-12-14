---
name: keepassxc
description: >-
  Manage passwords in the user's KeePassXC database (/home/dm/Documents/Passwords.kdbx)
  via keepassxc-cli using the hardware USB key file (keepassxc.keyx). Use whenever the
  user asks to look up, list, search, add, update, generate, copy, or remove passwords
  or credentials in KeePassXC.
---

# KeePassXC Password Manager Workflow

Use `keepassxc-cli` to manage entries in the user's KeePassXC database unlocked via their USB key file.

## Environment & Paths

- **CLI binary:** `/usr/bin/keepassxc-cli`
- **Database:** `/home/dm/Documents/Passwords.kdbx`
- **Key file:** `keepassxc.keyx` stored on the user's Kingston DataTraveler USB drive (typically mounted at `/run/media/dm/UBUNTU 26_0/keepassxc.keyx`)
- **Authentication:** Key-file only (`--no-password -k "$KEYFILE"`).

## Step 1: Locate the USB Key File

Before running any `keepassxc-cli` command, resolve the mounted key file path dynamically (do not hardcode if the mount point changes):

```bash
DB="/home/dm/Documents/Passwords.kdbx"
KEYFILE=$(find /run/media/dm /media/dm -maxdepth 2 -name "keepassxc.keyx" 2>/dev/null | head -n 1)
```

If `$KEYFILE` is empty:
1. Check `lsblk -o NAME,TRAN,SIZE,VENDOR,MODEL,LABEL,MOUNTPOINT` to see if the Kingston DataTraveler USB drive is plugged in or unmounted.
2. If not plugged in, ask the user to insert their USB drive and stop.

## Common Operations

### List Entries
```bash
keepassxc-cli ls --no-password -k "$KEYFILE" "$DB"
```
Add `-R` to list recursively across groups.

### Search Entries
```bash
keepassxc-cli search --no-password -k "$KEYFILE" "$DB" "<query>"
```

### View Entry Details (Without Exposing Password)
```bash
keepassxc-cli show --no-password -k "$KEYFILE" "$DB" "<entry>"
```

### Retrieve or Copy a Password
- **Copy to clipboard (preferred when the user just needs to paste it):**
  ```bash
  keepassxc-cli clip --no-password -k "$KEYFILE" "$DB" "<entry>" 15
  ```
- **Print password (only when the user explicitly asks to see it or another tool needs it):**
  ```bash
  keepassxc-cli show --no-password -k "$KEYFILE" -s -a Password "$DB" "<entry>"
  ```
  Other attributes: `-a UserName`, `-a URL`, `-a Notes`.

### Add a New Entry
Pass the password via stdin with `-p` (include `-u`, `--url`, `--notes` only if provided by the user):

```bash
printf '%s\n' '<password>' | keepassxc-cli add --no-password -k "$KEYFILE" -p "$DB" "<entry>"
```

To generate a strong password automatically instead of supplying one, replace `-p` with `-g` (e.g., `-g -L 20 -l -U -n -s`).

### Edit an Existing Entry
- Update password:
  ```bash
  printf '%s\n' '<new_password>' | keepassxc-cli edit --no-password -k "$KEYFILE" -p "$DB" "<entry>"
  ```
- Update metadata (`-u <user>`, `--url <url>`, `--notes <notes>`, `-t <new_title>`):
  ```bash
  keepassxc-cli edit --no-password -k "$KEYFILE" -u "<username>" "$DB" "<entry>"
  ```

### Remove an Entry
Confirm with the user before deleting an entry:
```bash
keepassxc-cli rm --no-password -k "$KEYFILE" "$DB" "<entry>"
```

## Verification After Writes

After adding or editing an entry:
1. Confirm the entry appears in `keepassxc-cli ls --no-password -k "$KEYFILE" "$DB"`.
2. Verify the stored password matches without printing it to stdout:
   ```bash
   test "$(keepassxc-cli show --no-password -k "$KEYFILE" -s -a Password "$DB" "<entry>")" = '<password>' && echo "VERIFIED_MATCH"
   ```

## Security Rules

- **Never** read, print, copy, or back up the contents of `keepassxc.keyx`.
- **Avoid echoing plaintext passwords** in terminal output or chat replies unless the user explicitly asks to see them.
- If `keepassxc-cli` ever fails with a credentials error (e.g., if the user later adds a master password to the database), do not guess passwords—inform the user.
