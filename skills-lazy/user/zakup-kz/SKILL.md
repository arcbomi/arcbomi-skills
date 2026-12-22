---
name: zakup-kz
description: >-
  Kazakhstan procurement on zakup.gov.kz, zakup.sk.kz, and
  eurasiantech-tender.kz. Sign in with ЭЦП, search lots, extract specs and
  contracts, prepare tender briefs, submit bids, and verify awards.
---

Zakup / Kazakhstan Procurement

Platforms:
1. Goszakup: 'zakup.gov.kz' (unified portal; never use old portals for search, browsing, or scraping).
2. Samruk-Kazyna: 'zakup.sk.kz' (state-company buyers via workspace 'tenders' CLI).
3. EurasianTech-Tender: 'eurasiantech-tender.kz' (corporate B2B portal).

Primary CLI ([zakup](scripts/zakup)):
1. 'zakup preflight [--session SESSION] [--p12 P12]': verify CryptoSocket (6126/6127), NCALayer (13579), optional cert, USB KeePassXC keyfile, and session.
2. 'zakup login --p12 P12 [--session SESSION] [--certificate-entry ENTRY] [--portal-entry ENTRY] [--account-type ENTREPRENEUR|INDIVIDUAL]': sign in to 'playwright-cli -s=egov' via KeePassXC and Kalkan.
3. 'zakup search <query> [--platform gov|eurasiantech] [--tab active|archive|canceled]': print search URL.
4. 'zakup find [keywords...] [--platform gov|eurasiantech] [--tab active|archive|canceled] [--limit N] [--workspace DIR] [--per-keyword] [--stream] [--strict] [--new] [--max-budget KZT]': search open lots (retries 3x at 15/30/60 s; exit 2 = partial search).
5. 'zakup brief <lot> [--platform gov|eurasiantech] [--tab active|archive|canceled] [--announcement A] [--save DIR | --text spec|contract]': lot JSON, saved docs, or extracted text.
6. 'zakup status <announcement> <application> [--session SESSION]': persisted gov bid status (omit '-1' suffix).
7. 'zakup results <lot> [--announcement A] [--cabinet] [--save-protocol DIR] [--session SESSION]': awards, protocols, and parsed bidder tables.

Core workflow:
1. Search with 'zakup find' (gov or eurasiantech) or workspace 'tenders' CLI (Samruk-Kazyna); check 'giveup/' before recommending any lot.
2. On 'find a zakup', run 'zakup brief <lot> --save <dir>/docs' (or '--text spec|contract'), read full spec and draft contract, and deliver a bid-ready brief before bidding.
3. Check tariffs, security, eligibility, and tax debt freshness before committing.
4. For authorized gov bids, run 'zakup preflight', encrypt price (CryptoSocket), sign (NCALayer), publish, and verify via 'zakup status'.
5. After deadline, verify winners and protocols with 'zakup results'.

Guardrails:
1. NEVER use old portals ('procurement.gov.kz', 'old.goszakup.gov.kz', or 'v3bl.goszakup.gov.kz' for search, browsing, or scraping); always use unified 'zakup.gov.kz' ('v3bl.goszakup.gov.kz/files/download_file/...' is only the file CDN URL returned by 'zakup.gov.kz' API).
2. Workspaces: detect active workspace or pass '--workspace DIR' ('selecting/', 'lost/', 'giveup/', 'review/', 'docs/'). Follow workspace 'selecting.md' / 'selecting rule.md' and use workspace 'tenders' CLI when present. Add declined lots to 'giveup/' only after user decline. You MUST update memory.md and todo.md on every verified change.
3. Auth and secrets: reuse 'playwright-cli -s=egov' (Firefox; no Chrome MCP) and verify supplier identity first. Query [KeePassXC](../keepassxc/SKILL.md) at runtime for portal entries, cert entries, and '.p12' paths; never hardcode company names, workspace paths, or cert filenames, never log secrets, and never scan '/'.
4. Recovery: never claim no tenders after exit 2 (retry failed queries only). On timeout/503, reuse IDs, check status before retrying, and note blocked hosts. Never rank by title alone.

References (read only what the current step needs):
1. [Sign-in and SSO](references/sign-in.md): 'zakup login', KeePassXC runtime rules, manual ЭЦП WebSocket SSO, VPN/WARP notes.
2. [NCALayer and CryptoSocket](references/ncalayer-cryptosocket.md): headless 'NURSignBundle' install and Wine/Docker CryptoSocket setup.
3. [Gov search and workspaces](references/gov-search-and-workspaces.md): unified search URLs, ЕНС ТРУ terms, workspace folders, 'giveup/', timeout recovery.
4. [Tender brief and specs](references/brief-and-specs.md): brief checklist, 'general-files/' group matching, spec/contract extraction, OCR.
5. [Pre-bid review and awards](references/pre-bid-and-awards.md): paid service tariffs, eligibility/security, award verification, Order No. 687 timing.
6. [Bid submission](references/submission.md): tax debt and wallet caveats, CryptoSocket/NCALayer desktop batches, Step 5 publish checks.
7. [Samruk-Kazyna](references/samruk.md): 'zakup.sk.kz' discovery, 'tenders' CLI, RU+KZ profiles, radar, TRU/model '--match', retries.
8. [EurasianTech-Tender](references/eurasiantech.md): 'eurasiantech-tender.kz' CLI, HTML parsing, headers, auth-gated specs, login methods.
