"""Public Tizilim (ex-NADLoC, api.tizilim.gov.kz) search and tender/lot summaries."""

from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from http.client import HTTPException
import json
from pathlib import Path
import re
import sys
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from zakup_core.errors import (
    NotFoundError,
    PartialSearchFailureError,
    PortalParseError,
    ZakupError,
    classify_network_error,
)
from zakup_core.keywords import apply_keyword_filters, format_filter_summary
from zakup_core.workspace import ALMATY, state_dirs_for_read, tracked_lots

API_ORIGIN = "https://api.tizilim.gov.kz/api/public"
PORTAL_ORIGIN = "https://public.tizilim.gov.kz"
DEFAULT_STATUS = "PUBLISHED"
HEADERS = {
    "Accept": "application/json",
    "User-Agent": (
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    ),
}


def public_tender_url(number):
    return f"{PORTAL_ORIGIN}/ru/common/tender?{urlencode({'search': str(number or '')})}"


def search_url(query="", *, tenders=False, statuses=None, all_statuses=False, page=1, per_page=20):
    endpoint = "tenders" if tenders else "lots"
    params = []
    if not all_statuses:
        active_statuses = list(statuses) if statuses else [DEFAULT_STATUS]
        for st in active_statuses:
            if st:
                params.append(("status[]", str(st)))
    if query:
        params.append(("search", str(query)))
    params.append(("page", str(page)))
    params.append(("per_page", str(per_page)))
    return f"{API_ORIGIN}/{endpoint}?{urlencode(params)}"


def fetch_json(url):
    last_error = None
    for timeout in (15, 30, 60):
        try:
            request = Request(url, headers=HEADERS)
            with urlopen(request, timeout=timeout) as response:
                raw = response.read().decode("utf-8", errors="replace")
            try:
                return json.loads(raw)
            except json.JSONDecodeError as exc:
                raise PortalParseError(
                    f"Tizilim returned invalid JSON: {exc}",
                    platform="tizilim",
                ) from exc
        except HTTPError as error:
            if error.code not in (429, 500, 502, 503, 504):
                raise classify_network_error(error, platform="tizilim") from error
            last_error = error
        except (URLError, TimeoutError, HTTPException, OSError) as error:
            last_error = error
        time.sleep(2)
    raise classify_network_error(last_error, platform="tizilim") from last_error


def _parse_float(value):
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    text = re.sub(r"\s+", "", str(value).replace("\xa0", "")).replace(",", ".")
    if not text:
        return None
    try:
        return float(text)
    except ValueError:
        return None


def _parse_dt(raw):
    if not raw:
        return None
    text = str(raw).strip()
    if not text:
        return None
    # Normalize "+05" -> "+05:00" for Python < 3.11 compatibility
    text = re.sub(r"([+-]\d{2})$", r"\1:00", text)
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(text)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=ALMATY)
        return dt.astimezone(ALMATY).isoformat()
    except ValueError:
        return text


def _pick_localized(obj, base_key="name"):
    if isinstance(obj, str):
        return obj.strip()
    if not isinstance(obj, dict):
        return ""
    for suffix in ("_ru", "_kz", "_en", ""):
        val = obj.get(f"{base_key}{suffix}") if suffix else obj.get(base_key)
        if isinstance(val, str) and val.strip():
            return " ".join(val.split())
    return ""


def _safe_identifier(value, fallback="0"):
    cleaned = re.sub(r"(?:[^\w.-]|_)+", "-", str(value or "").strip()).strip("-")
    if not cleaned or not cleaned[0].isdigit():
        return str(fallback)
    return cleaned


def normalize_record(item, *, is_tender=False):
    if not isinstance(item, dict):
        raise PortalParseError("Expected JSON object in Tizilim data array.", platform="tizilim")

    raw_number = item.get("number")
    raw_id = item.get("id")
    number_str = str(raw_number).strip() if raw_number is not None else (str(raw_id).strip() if raw_id is not None else "")
    id_str = str(raw_id).strip() if raw_id is not None else number_str

    title = (
        item.get("name_ru")
        or item.get("name_kz")
        or item.get("name_en")
        or item.get("title")
        or ""
    )
    title = " ".join(str(title).split())

    customer_obj = item.get("customer")
    if isinstance(customer_obj, dict):
        customer_name = _pick_localized(customer_obj, "name")
        customer_bin = str(
            item.get("company_id")
            or customer_obj.get("company_id")
            or customer_obj.get("bin")
            or ""
        ).strip() or None
    else:
        customer_name = " ".join(str(customer_obj or "").split())
        customer_bin = str(item.get("company_id") or "").strip() or None

    status_raw = item.get("status")
    status_str = _pick_localized(status_raw, "name") if isinstance(status_raw, dict) else str(status_raw or "").strip()

    type_raw = item.get("type")
    method_str = _pick_localized(type_raw, "name") if isinstance(type_raw, dict) else str(type_raw or "").strip()

    amount = _parse_float(item.get("amount"))
    deadline = _parse_dt(item.get("end_date") or item.get("deadline"))
    start_date = _parse_dt(item.get("start_date"))
    enstru = str(item.get("code") or "").strip() or None

    ann_id = _safe_identifier(number_str, fallback=id_str or "0")
    lot_id = _safe_identifier(id_str, fallback=ann_id)

    record = {
        "platform": "tizilim",
        "kind": "tender" if is_tender else "lot",
        "id": id_str,
        "number": number_str,
        "announcement": ann_id,
        "lot": lot_id,
        "title": title,
        "title_kk": item.get("name_kz"),
        "description": item.get("description_ru") or item.get("description_kz"),
        "enstru": enstru,
        "customer": customer_name,
        "customer_bin": customer_bin,
        "buyer": customer_name,
        "amount": amount,
        "budget_kzt": amount,
        "quantity": _parse_float(item.get("quantity")),
        "method": method_str,
        "status": status_str,
        "start_date": start_date,
        "deadline": deadline,
        "deadline_almaty": deadline,
        "url": public_tender_url(number_str or id_str),
        "matched_keywords": [],
    }
    if is_tender:
        record["lots_count"] = item.get("lots_count")
        record["offers_count"] = item.get("offers_count")
    return record


def parse_response(payload, *, is_tender=False):
    if not isinstance(payload, dict) or not isinstance(payload.get("data"), list):
        raise PortalParseError(
            "Unexpected Tizilim API response structure (missing 'data' list).",
            platform="tizilim",
        )
    items = [normalize_record(row, is_tender=is_tender) for row in payload["data"]]
    meta = payload.get("meta") if isinstance(payload.get("meta"), dict) else {}
    last_page = int(meta.get("last_page") or 1)
    return items, last_page


def tracked_tizilim(workspace, include_selecting):
    if not workspace or not Path(workspace).is_dir():
        return set(), set()
    workspace = Path(workspace)
    excluded_lots, excluded_announcements = tracked_lots(workspace, include_selecting)
    excluded_lots = {s.upper() for s in excluded_lots}
    excluded_announcements = {s.upper() for s in excluded_announcements}
    directories = []
    for state in ("1_giveup", "3_lost", "2_submitted", "3_won"):
        directories.extend(state_dirs_for_read(workspace, state))
    if include_selecting:
        directories.extend(state_dirs_for_read(workspace, "1_selecting"))
        directories.append(workspace)
    for directory in directories:
        for entry in directory.glob("*/"):
            if not entry.is_dir():
                continue
            parts = entry.name.split("_", 1)
            if parts:
                excluded_announcements.add(parts[0].upper())
                excluded_lots.add(parts[-1].upper())
    return excluded_lots, excluded_announcements


def search_items(
    keyword,
    *,
    tenders=False,
    statuses=None,
    all_statuses=False,
    per_page=50,
    max_pages=5,
):
    items = []
    seen = set()
    page = 1
    while page <= max_pages:
        url = search_url(
            keyword,
            tenders=tenders,
            statuses=statuses,
            all_statuses=all_statuses,
            page=page,
            per_page=per_page,
        )
        payload = fetch_json(url)
        page_items, last_page = parse_response(payload, is_tender=tenders)
        if not page_items:
            break
        added = 0
        for item in page_items:
            key = item["id"] or item["number"]
            if key not in seen:
                seen.add(key)
                items.append(item)
                added += 1
        if added == 0 or page >= last_page:
            break
        page += 1
    return items


def find_lots(
    keywords,
    limit,
    workspace,
    new_only,
    min_price=None,
    max_budget=None,
    *,
    tenders=False,
    statuses=None,
    all_statuses=False,
    strict=False,
    per_keyword=False,
    stream=False,
    keyword_sets=None,
    no_filters=False,
):
    excluded_lots, excluded_announcements = tracked_tizilim(workspace, new_only)
    now = datetime.now(ALMATY)
    candidates = {}
    queries = list(dict.fromkeys(keywords)) if keywords else [""]
    matches_by_keyword = {}
    failures = []
    emitted = set()
    active_sets = [] if no_filters else list(keyword_sets or ())
    filtered_out = []

    with ThreadPoolExecutor(max_workers=3) as pool:
        searches = {
            pool.submit(
                search_items,
                keyword,
                tenders=tenders,
                statuses=statuses,
                all_statuses=all_statuses,
            ): keyword
            for keyword in queries
        }
        completed = as_completed(searches) if stream else searches
        for search in completed:
            keyword = searches[search]
            try:
                rows = search.result()
            except (ZakupError, URLError, TimeoutError, HTTPException, OSError) as error:
                failures.append(error)
                print(f"Search for {keyword!r} failed: {error}", file=sys.stderr)
                continue
            matches_by_keyword[keyword] = set()
            for item in rows:
                key = item["id"] or item["number"]
                if (
                    item["id"].upper() in excluded_lots
                    or item["number"].upper() in excluded_announcements
                    or item["announcement"].upper() in excluded_announcements
                ):
                    continue
                if min_price is not None and (item["amount"] is None or float(item["amount"]) < min_price):
                    continue
                if max_budget is not None and (item["amount"] is None or float(item["amount"]) > max_budget):
                    continue
                if strict and keyword:
                    haystack = f"{item['title']} {item.get('description') or ''} {item.get('enstru') or ''}".casefold()
                    words = set(re.findall(r"\w+", haystack))
                    if not set(re.findall(r"\w+", keyword.casefold())) <= words:
                        continue
                if active_sets:
                    _, dropped = apply_keyword_filters([item], active_sets, now=now)
                    if dropped:
                        filtered_out.extend(dropped)
                        continue
                matches_by_keyword[keyword].add(key)
                sort_key = (item["deadline"] or "9999-12-31T23:59:59+05:00", key)
                candidates[key] = (sort_key, item)
            if stream:
                matches = sorted(matches_by_keyword[keyword], key=lambda k: candidates[k][0])[:limit]
                for key in matches:
                    if key not in emitted:
                        emitted.add(key)
                        matched_kws = sorted(kw for kw, ids in matches_by_keyword.items() if kw and key in ids)
                        item_out = {**candidates[key][1], "matched_keywords": matched_kws}
                        print(json.dumps(item_out, ensure_ascii=False), flush=True)
                print(f"{keyword!r}: {len(matches)} results", file=sys.stderr, flush=True)

    if filtered_out:
        print(format_filter_summary(filtered_out), file=sys.stderr)

    if failures:
        print(f"Incomplete search: {len(failures)} of {len(searches)} queries failed.", file=sys.stderr)
        if len(failures) == len(searches):
            raise classify_network_error(failures[0], platform="tizilim")

    if per_keyword:
        selected = set()
        for matches in matches_by_keyword.values():
            selected.update(sorted(matches, key=lambda k: candidates[k][0])[:limit])
        ordered = []
        for key in selected:
            sort_key, item = candidates[key]
            matched_kws = sorted(kw for kw, ids in matches_by_keyword.items() if kw and key in ids)
            ordered.append((sort_key, {**item, "matched_keywords": matched_kws}))
        ordered.sort(key=lambda entry: entry[0])
    else:
        ordered = []
        for key, (sort_key, item) in candidates.items():
            matched_kws = sorted(kw for kw, ids in matches_by_keyword.items() if kw and key in ids)
            ordered.append((sort_key, {**item, "matched_keywords": matched_kws}))
        ordered.sort(key=lambda entry: entry[0])
        ordered = ordered[:limit]

    if not ordered and not failures:
        print("No tizilim.gov.kz items match.", file=sys.stderr)
    if not stream:
        print(json.dumps([item for _, item in ordered], ensure_ascii=False))
    if failures:
        raise PartialSearchFailureError(
            f"Incomplete search: {len(failures)} of {len(searches)} queries failed.",
            platform="tizilim",
            details={"failed": len(failures), "total": len(searches)},
        )


def brief_item(identifier):
    target = str(identifier or "").strip()
    if not target:
        raise ValueError("Provide a Tizilim tender number or lot ID.")

    tenders_payload = fetch_json(
        search_url(target, tenders=True, all_statuses=True, page=1, per_page=20)
    )
    tenders, _ = parse_response(tenders_payload, is_tender=True)
    exact_tenders = [
        t for t in tenders
        if t["number"].casefold() == target.casefold() or t["id"].casefold() == target.casefold()
    ]
    tender = exact_tenders[0] if exact_tenders else (tenders[0] if tenders else None)

    lots_payload = fetch_json(
        search_url(target, tenders=False, all_statuses=True, page=1, per_page=50)
    )
    lots, _ = parse_response(lots_payload, is_tender=False)
    exact_lots = [
        lot for lot in lots
        if lot["number"].casefold() == target.casefold() or lot["id"].casefold() == target.casefold()
    ]
    matched_lots = exact_lots or lots

    if tender is None and not matched_lots:
        raise NotFoundError(
            f"No Tizilim tender or lot found matching {target!r}.",
            platform="tizilim",
            hint="Verify the tender number (e.g. '2026.ОК-48660') or search via `zakup-tizilim find`.",
        )

    result = {
        "platform": "tizilim",
        "query": target,
        "tender": tender,
        "lots": matched_lots,
        "url": public_tender_url(tender["number"] if tender else target),
    }
    print(json.dumps(result, ensure_ascii=False))
