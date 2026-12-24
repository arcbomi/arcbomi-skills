Keyword sets, document scanning, and price benchmarks

Root 'keywords/*.yaml' schema (domain/product sets only):
Store reusable domain or product keyword sets in '<procurement_root>/keywords/<domain>.yaml' (never name these files after a specific company). Each YAML file defines:
1. 'id' and 'name': unique identifier and human-readable label.
2. 'platforms': optional list of target platforms ('goszakup', 'samruk', 'eurasiantech').
3. 'tru_codes': exact 15-digit ЕНС ТРУ codes (format 'XXXXXX.XXX.XXXXXX').
4. 'search_terms': mapping with 'ru' (Russian queries) and 'kk' (Kazakh queries) lists.
5. 'tech_doc_terms': mapping with 'must_any' (required domain signals, +10 each), 'boost' (positive signals, +3 each), and 'exclude' (disqualifying terms, -20 each, marks 'disqualified: true').
6. 'filters': optional hard filters applied automatically during 'find' and 'discover' (bypass with '--no-filters'): 'min_budget' (KZT), 'max_budget' (KZT), 'methods' (substring allowlist on procurement method), 'regions' (substring allowlist on location), 'exclude_customers' (substring blocklist on buyer), and 'min_days_left' (minimum days remaining before deadline).
7. 'research_meta': optional metadata recording research date, source notes, or version.

Company/client keyword groups ('keywords/groups/*.yaml'):
Store company or client groupings as pure YAML in '<procurement_root>/keywords/groups/<id>.yaml'. Each group file defines:
1. 'id' and 'name': required unique group identifier and company/client name.
2. 'bin': optional 12-digit company BIN string.
3. 'keyword_sets': required non-empty list of domain set IDs from 'keywords/*.yaml'.
4. 'platforms': optional list of target platforms ('goszakup', 'samruk', 'eurasiantech').
5. 'filters': optional group-level hard filters merged into all referenced sets during 'find' and 'discover'.
6. 'notes' and 'research_meta': optional notes or provenance metadata.
7. Pass repeatable '--group <name>' on 'find', 'discover', and 'scan-docs' across 'zakup-goszakup', 'zakup-samruk', 'zakup-eurasiantech', 'zakup scan-docs', and 'tenders' (combinable with '--keywords <set>').

Linking keyword sets and groups to platform workspaces ('selecting.yaml'):
1. In '<platform>/1_selecting/selecting.yaml', define pure YAML with 'keyword_sets: [set_a, set_b]' and/or 'keyword_groups: [client_a]' (plus optional 'keywords:', 'samruk_keywords:', and 'notes:').
2. 'discover' and 'scan-docs' resolve linked 'keyword_sets' and 'keyword_groups' automatically from '1_selecting/selecting.yaml' (with legacy 'selecting.md' frontmatter supported as read-only fallback), or override with repeatable '--keywords <set>' and '--group <group>'.

Keyword CLI and agent research loop:
1. 'zakup keywords list [--workspace DIR] [--json]': list all 'keywords/*.yaml' sets (text mode also prints a summary of 'keywords/groups/*.yaml').
2. 'zakup keywords groups [--workspace DIR] [--json]': list all company/client 'keywords/groups/*.yaml' groups.
3. 'zakup keywords show <name> [--group] [--workspace DIR] [--json]': inspect a keyword set or group (auto-detects groups when not found in 'keywords/*.yaml', or force with '--group').
4. 'zakup keywords validate [name] [--group] [--workspace DIR] [--json]': validate all 'keywords/*.yaml' sets and 'keywords/groups/*.yaml' groups, verifying required fields, numeric filter types, and that every group's referenced 'keyword_sets' exist (exits 10 on invalid YAML, schema errors, or broken references).
5. 'zakup keywords learn [--workspace DIR] [--json]': read-only feedback analyzer that scans '3_won/' (weight 2) and '1_selecting/' (weight 1) vs '1_giveup/' and '3_lost/' across platform workspaces to suggest missing ЕНС ТРУ codes, high-signal domain phrases, and recurring giveup/exclude terms.
6. Research loop: when new products, ЕНС ТРУ codes, or a company registry extract (Выписка РКТП / СТ-KZ) arrive, persist domain 'keywords/<domain>.yaml' sets plus 'keywords/groups/<company>.yaml', run 'zakup keywords validate', and iterate with 'zakup keywords learn' after reviewing/pruning lots.

Technical document scanning ('zakup scan-docs'):
1. Command: 'zakup scan-docs <lot_dir|docs_dir|file> [--keywords SET] [--group GROUP] [--workspace DIR] [--json]' (also available as '<platform-cli> scan-docs').
2. Scans extracted '.txt' files (and '.pdf'/'.docx'/'.doc' when no sibling '.txt' exists) against 'tech_doc_terms' and outputs 'verdict' ('strong_match', 'match', 'weak_match', 'no_match', or 'disqualified'), 'score', matched terms, and line snippets.
3. Scanned-PDF OCR fallback: if 'pdftotext' yields fewer than 40 non-whitespace characters (or a saved '.txt' is nearly empty with a sibling '.pdf'), 'scan-docs' automatically runs 'pdftoppm' + 'tesseract' using available 'rus'/'kaz'/'eng' packs (up to 30 pages). Missing OCR tools never crash; they record 'ocr_skipped: true' and a warning.
4. Key procurement indicator extraction: regex-extracts 'delivery_terms' (delivery/service period lines), 'warranty' (warranty period lines), and boolean flags with evidence lines for 'st_kz_or_local_cert' (CT-KZ/ST-KZ/local content), 'requires_labor_resources' (specialists/labor resources), and 'requires_material_resources' (equipment/material resources).

Historical price and competitor benchmark ('zakup-goszakup benchmark'):
1. Command: 'zakup-goszakup benchmark --tru <ENS_TRU> | --query <TEXT> [--limit N] [--json]'.
2. Queries completed Goszakup lots on unified 'zakup.gov.kz', fetches award winners, and reports sample size, planned vs winning amounts, average/median/min/max discount %, and top winning suppliers with win counts and average discount.
3. Use before pricing a bid to calibrate margin and antidumping risk against recent market clearing prices.
