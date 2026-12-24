Subsoil and Corporate Portals (Tizilim, Mitwork, ERG)

Three Tier-1 Kazakhstan subsoil and corporate procurement portals integrated into 'zakup-kz' with standalone CLIs and 'zakup <platform>' router aliases.

Tizilim / ex-NADLoC ('api.tizilim.gov.kz', 'public.tizilim.gov.kz'):
1. Scope: mandatory public procurement registry for Kazakhstan subsoil users (mining, oil, gas, metallurgy), including Kazakhmys and Kazzinc subsoil tenders.
2. CLI commands (router aliases: 'tizilim', 'nadloc', 'tz'):
   a. 'zakup-tizilim search "трансформатор" [--tenders] [--status PUBLISHED] [--all-statuses]'
   b. 'zakup-tizilim find "КТП" "трансформатор" [--tenders] [--keywords SET] [--group GROUP] [--workspace DIR] [--min-price KZT] [--max-budget KZT] [--limit 10] [--json]'
   c. 'zakup-tizilim discover --workspace DIR [--group GROUP | --keywords SET] [--tenders] [--limit 25]'
   d. 'zakup-tizilim brief <tender_number_or_lot_id>' (fetches matching tender + lots across all statuses)
3. API mechanics: queries 'https://api.tizilim.gov.kz/api/public/lots' (default) or '/tenders' (with '--tenders') using 'status[]=PUBLISHED', 'search=<kw>', 'page', and 'per_page'. Normalized records include 'id', 'number', 'title', 'enstru' ('code'), 'customer', 'customer_bin' ('company_id'), 'amount' (KZT), 'status', 'deadline' ('end_date'), 'url' ('https://public.tizilim.gov.kz/ru/common/tender?search=<number>'), and 'matched_keywords'.

Mitwork / EEP ('eep.mitwork.kz'):
1. Scope: Eurasian Electronic Portal (quasi-public enterprises, utilities, industrial and commercial B2B).
2. CLI commands (router aliases: 'mitwork', 'eep', 'mw'):
   a. 'zakup-mitwork search "трансформатор" [--status 5] [--all-statuses]'
   b. 'zakup-mitwork find "КТП" [--keywords SET] [--group GROUP] [--workspace DIR] [--min-price KZT] [--max-budget KZT] [--limit 10] [--json]'
   c. 'zakup-mitwork discover --workspace DIR [--group GROUP | --keywords SET] [--limit 25]'
   d. 'zakup-mitwork brief <lot_id_or_url>' (fetches full lot detail, deadline, delivery terms, location, and public document download URLs)
3. HTML parser mechanics: uses stdlib 'html.parser' on 'https://eep.mitwork.kz/ru/publics/lots?filter[search]=<kw>&filter[lot_status]=5' (status '5' = active/published) and 'https://eep.mitwork.kz/ru/publics/lot/<id>'. Listing extracts 'id', 'title', 'description', 'enstru' (KTRU badge), 'customer', 'customer_bin', 'amount' (KZT), 'status', and 'url'. Detail ('brief') adds 'deadline', 'method', 'delivery_terms', 'location', and 'documents' with direct '/ru/files/download/<hash>/?buyId=...' links.

ERG ('torgi.erg.kz'):
1. Scope: Eurasian Resources Group corporate procurement (SSGPO, Kazchrome, Kazakhstan Aluminium Smelter, Pavlodar Energy, Shubarkol Komir, etc.).
2. CLI commands (router aliases: 'erg', 'torgi-erg'):
   a. 'zakup-erg search "трансформатор"'
   b. 'zakup-erg find "трансформатор" [--keywords SET] [--group GROUP] [--workspace DIR] [--limit 10] [--json]'
   c. 'zakup-erg discover --workspace DIR [--group GROUP | --keywords SET] [--limit 25]'
   d. 'zakup-erg brief <id_or_num>' (matches active auction by numeric 'ID' or 'NUM' such as 'T/55143/21/12/26')
3. API mechanics and safety guard: queries 'https://torgi.erg.kz/api/SupplierAuctionService/GetAuctions?AuStatus=4&EstmcPosName=<kw>'. ALWAYS enforces 'AuStatus=4' (active) unless an explicit date range is given; calling the endpoint unbounded attempts to return ~472k historical records and times out. Normalized records include 'id', 'number' ('NUM'), 'title' ('DETAILED_NAME_PURCHASE_SUBJECT' / 'MAIN_CATEGORY_TITLE' / 'MAIN_CATEGORY_TRU_TITLE'), 'category' ('MAIN_CATEGORY_TRU_TITLE'), 'customer', 'deadline' ('CO_TAKING_END_DATE_1'), 'contact' ('name', 'email', 'phone'), 'position_count', 'url' ('https://torgi.erg.kz/contests'), and 'matched_keywords'.

Shared behavior across all three CLIs:
1. All three support 'list', 'move', 'scan-docs', '--keywords', '--group', '--workspace', '--no-filters', '--per-keyword', '--stream', '--strict', '--new', '--json', and typed 'ZakupError' codes (exit 2 on 'PARTIAL_SEARCH_FAILURE', exit 41 on 'PORTAL_PARSE_ERROR', exit 50 on 'NOT_FOUND'). Note: ERG listings omit budget/method/location and Mitwork listings omit deadline/method/location, so pass '--no-filters' if your keyword YAML defines those filter fields.
2. Concurrency is capped at 3 workers with 3x retry (15/30/60 s timeouts, 2 s backoff).
