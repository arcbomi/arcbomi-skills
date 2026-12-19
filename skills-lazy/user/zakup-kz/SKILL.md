---
name: zakup-kz
description: >-
  Kazakhstan government procurement on zakup.gov.kz and goszakup.gov.kz.
  Sign in with ЭЦП, find lots, review specs, and submit or verify bids and awards.
---

# Zakup / Goszakup

Use [`zakup`](scripts/zakup) directly for routine tasks:

- `zakup preflight` — check CryptoSocket, NCALayer, `.p12`, USB keyfile, and session.
- `zakup login` — sign in to `playwright-cli -s=egov` via KeePassXC + Kalkan.
- `zakup find [keywords] [--limit N]` — open website lots, skipping `~/zakup/giveup/` and `~/zakup/lost/`.
- `zakup brief <lot> [--announcement A] [--save DIR | --text spec|contract]` — lot JSON, saved docs, or text.
- `zakup status <ann_id> <app_id>` — persisted bid status and actions.
- `zakup results <lot> [--cabinet] [--save-protocol DIR]` — awards, protocol PDF/TXT, and parsed bids.

## Workflow

1. **Lean context:** One agent by default. Run `zakup brief --save <dir>/docs`, then `rg -n -C 2` on `.txt` files; read surrounding clauses if ambiguous. Review spec and contract before recommending.
2. **Folders (`memory.md`, `todo.md`, `docs/`):**
   - Candidates: `~/zakup/selecting/<announcement>_<slug>/` (add lot if multiple).
   - Authorized / active: `~/zakup/`. Lost bids: `~/zakup/lost/<announcement>_<slug>/` (move after award protocol confirms non-win). Declined: `~/zakup/giveup/` keeping its Markdown format so `zakup find` skips them.
   - Store IDs, Almaty deadline, budget, verified terms/sources, pricing, security, and status in `memory.md`; blockers/next actions in `todo.md`.
3. **Auth & secrets:** Reuse `playwright-cli -s=egov`; verify supplier first. Read passwords via [KeePassXC](../keepassxc/SKILL.md); keep secrets out of files, args, logs, and checkpoints. See [sign-in](references/sign-in.md).
4. **Deliverables:** On "find a zakup", run CLI and deliver a [tender brief](references/research.md#tender-brief) first. On authorized bids, run `zakup preflight` and follow [submission](references/submission.md).
5. **Recovery:** On timeout/503, check status before retrying and note blocked hosts. Update `memory.md` and `todo.md` on verified changes.
