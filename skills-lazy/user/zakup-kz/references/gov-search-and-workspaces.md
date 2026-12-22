Government lot discovery and workspace conventions

Active government lots:
1. Run 'zakup find' first (optionally with quoted keywords, '--workspace DIR', '--new', '--max-budget KZT', '--strict', '--per-keyword', '--stream', '--limit N'). It searches open government lots, adds website matches filed under general information-system support by default, excludes archived lots, and sorts Almaty and RFQ first. Use 'zakup search "<query>"' as a fallback link.
2. Unified platform search (ONLY supported search portal; newest first across all 5 platforms with accurate live statuses — never use 'procurement.gov.kz', 'old.goszakup.gov.kz', or 'v3bl.goszakup.gov.kz' for search or browsing):
   'https://zakup.gov.kz/home/lots?limit=20&q=<QUERY>&system_id__in=1__2__3__6__7'
3. Useful ЕНС ТРУ keywords for IT and website tenders: 'сайт' (broadest, catches development and maintenance), 'Работы по разработке/созданию сайтов' (new builds, usually ЗЦП with 2-business-day windows), and 'Услуги по технической поддержке сайтов' (maintenance, sometimes includes redesigns).

Workspace and folder conventions:
1. Read the active workspace's 'selecting.md' or 'selecting rule.md' for current tariff limits, budget ceilings, and search rules.
2. Put shortlisted candidates under '<workspace>/selecting/<announcement>_<slug>/' (include lot number if multiple) and authorized or active bids directly under '<workspace>/<announcement>_<slug>/' so 'zakup find --new' tracks them. Move bids to '<workspace>/lost/<announcement>_<slug>/' only after an award protocol confirms a non-win.
3. Keep downloaded specifications and contracts in '<lot_dir>/docs/' and search extracted '.txt' files with 'rg -n -C 2' (inspect surrounding clauses if ambiguous).
4. You MUST update 'memory.md' (IDs, Almaty deadline, budget, verified terms/sources, pricing, security, status) and 'todo.md' (blockers and next actions) on every verified change.

Declined lots ('giveup/'):
1. Check '<workspace>/giveup/' against announcement and lot numbers before recommending any lot. A closed or unsuitable lot belongs in 'giveup/' only once the user declines it.
2. Keep one Markdown file per announcement/lot in 'giveup/' so 'zakup find' skips it. Record decline date, IDs, official link, budget, deadline with timezone, useful findings, and links to any saved tender files. Attribute reasons to the user only if stated.

Timeouts and HTTP 503 recovery:
1. 'zakup find' retries transient failures 3x (15/30/60 s). Exit code 2 means partial search: retry only failed keywords and never claim no tenders exist.
2. On timeout or HTTP 503, reuse IDs from the first search, check status before retrying, and note blocked hosts in 'memory.md'.
