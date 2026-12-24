"""Public ERG (torgi.erg.kz) corporate auction search and summaries."""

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

API_URL = "https://torgi.erg.kz/api/SupplierAuctionService/GetAuctions"
CONTESTS_URL = "https://torgi.erg.kz/contests"
ACTIVE_STATUS = 4
HEADERS = {
    "Accept": "application/json",
    "User-Agent": (
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    ),
}


def search_url(query="", *, au_status=ACTIVE_STATUS, start_date=None, end_date=None):
    """Build GetAuctions URL. Always enforces AuStatus=4 unless explicit start_date & end_date are provided."""
    params = []
    if start_date and end_date:
        if au_status is not None and str(au_status) != "":
            params.append(("AuStatus", str(au_status)))
        params.append(("StartDate", str(start_date)))
        params.append(("EndDate", str(end_date)))
    else:
        params.append(("AuStatus", str(ACTIVE_STATUS)))
    if query:
        params.append(("EstmcPosName", str(query)))
    return f"{API_URL}?{urlencode(params)}"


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
                    f"ERG API returned invalid JSON: {exc}",
                    platform="erg",
                ) from exc
        except HTTPError as error:
            if error.code not in (429, 500, 502, 503, 504):
                raise classify_network_error(error, platform="erg") from error
            last_error = error
        except (URLError, TimeoutError, HTTPException, OSError) as error:
            last_error = error
        time.sleep(2)
    raise classify_network_error(last_error, platform="erg") from last_error


def _parse_dt(raw):
    if not raw:
        return None
    text = str(raw).strip()
    if not text:
        return None
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(text)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=ALMATY)
        return dt.astimezone(ALMATY).isoformat()
    except ValueError:
        return text


def _pick_title(item):
    for key in ("DETAILED_NAME_PURCHASE_SUBJECT", "MAIN_CATEGORY_TITLE", "MAIN_CATEGORY_TRU_TITLE"):
        val = item.get(key)
        if isinstance(val, str):
            cleaned = " ".join(val.split())
            if cleaned and cleaned != "-":
                return cleaned
    return ""


def _pick_customer(item):
    for key in ("CustomerNameForAu", "Customers", "InnerCustomers", "CustomerShortName"):
        val = item.get(key)
        if isinstance(val, str) and val.strip():
            return " ".join(val.split())
    return ""


def normalize_record(item):
    if not isinstance(item, dict):
        raise PortalParseError("Expected JSON object in ERG GetAuctionsResult array.", platform="erg")

    raw_id = item.get("ID")
    id_str = str(raw_id).strip() if raw_id is not None else ""
    number = str(item.get("NUM") or "").strip()
    title = _pick_title(item)
    category = " ".join(str(item.get("MAIN_CATEGORY_TRU_TITLE") or "").split())
    customer = _pick_customer(item)
    deadline = _parse_dt(item.get("CO_TAKING_END_DATE_1") or item.get("CO_TACKING_END_DATE_2"))
    publish_date = _parse_dt(item.get("PUBLISH_DATE_1") or item.get("CREATE_DATE"))

    contact = {
        "name": " ".join(str(item.get("ContactFullName") or item.get("ContactName") or "").split()),
        "email": str(item.get("CONTACT_EMAIL") or "").strip(),
        "phone": str(item.get("CONTACT_PHONE") or "").strip(),
    }

    return {
        "platform": "erg",
        "id": id_str,
        "number": number,
        "announcement": id_str or "0",
        "lot": id_str or "0",
        "title": title,
        "category": category,
        "customer": customer,
        "buyer": customer,
        "deadline": deadline,
        "deadline_almaty": deadline,
        "publish_date": publish_date,
        "contact": contact,
        "position_count": item.get("PositionCount"),
        "status": item.get("STATUS"),
        "stage": item.get("STAGE"),
        "is_closed": bool(item.get("IsClosed", False)),
        "url": CONTESTS_URL,
        "matched_keywords": [],
    }


def parse_response(payload):
    if isinstance(payload, list):
        rows = payload
    elif isinstance(payload, dict) and isinstance(payload.get("GetAuctionsResult"), list):
        rows = payload["GetAuctionsResult"]
    else:
        raise PortalParseError(
            "Unexpected ERG API response structure (missing 'GetAuctionsResult' list).",
            platform="erg",
        )
    return [normalize_record(row) for row in rows]


def tracked_erg(workspace, include_selecting):
    if not workspace or not Path(workspace).is_dir():
        return set(), set()
    workspace = Path(workspace)
    excluded_lots, excluded_announcements = tracked_lots(workspace, include_selecting)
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
            m = re.match(r"^([0-9]+)_([0-9]+)", entry.name)
            if m:
                excluded_announcements.add(m.group(1))
                excluded_lots.add(m.group(2))
    return excluded_lots, excluded_announcements


def search_auctions(keyword, *, au_status=ACTIVE_STATUS, start_date=None, end_date=None):
    url = search_url(keyword, au_status=au_status, start_date=start_date, end_date=end_date)
    payload = fetch_json(url)
    return parse_response(payload)


def find_lots(
    keywords,
    limit,
    workspace,
    new_only,
    *,
    au_status=ACTIVE_STATUS,
    start_date=None,
    end_date=None,
    strict=False,
    per_keyword=False,
    stream=False,
    keyword_sets=None,
    no_filters=False,
):
    excluded_lots, excluded_announcements = tracked_erg(workspace, new_only)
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
                search_auctions,
                keyword,
                au_status=au_status,
                start_date=start_date,
                end_date=end_date,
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
                if item["id"] in excluded_lots or item["announcement"] in excluded_announcements:
                    continue
                if strict and keyword:
                    haystack = f"{item['title']} {item.get('category') or ''}".casefold()
                    words = set(re.findall(r"\w+", haystack))
                    if not set(re.findall(r"\w+", keyword.casefold())) <= words:
                        continue
                if active_sets:
                    _, dropped = apply_keyword_filters([item], active_sets, now=now)
                    if dropped:
                        filtered_out.extend(dropped)
                        continue
                matches_by_keyword[keyword].add(item["id"])
                sort_key = (item["deadline"] or "9999-12-31T23:59:59+05:00", item["id"])
                candidates[item["id"]] = (sort_key, item)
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
            raise classify_network_error(failures[0], platform="erg")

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
        print("No torgi.erg.kz auctions match.", file=sys.stderr)
    if not stream:
        print(json.dumps([item for _, item in ordered], ensure_ascii=False))
    if failures:
        raise PartialSearchFailureError(
            f"Incomplete search: {len(failures)} of {len(searches)} queries failed.",
            platform="erg",
            details={"failed": len(failures), "total": len(searches)},
        )


def brief_auction(identifier, *, au_status=ACTIVE_STATUS, start_date=None, end_date=None):
    target = str(identifier or "").strip()
    if not target:
        raise ValueError("Provide an ERG auction ID (e.g. 629711) or number (e.g. T/55143/21/12/26).")
    items = search_auctions("", au_status=au_status, start_date=start_date, end_date=end_date)
    target_cf = target.casefold()
    matched = [
        item for item in items
        if item["id"].casefold() == target_cf or item["number"].casefold() == target_cf
    ]
    if not matched:
        raise NotFoundError(
            f"No ERG auction found matching {target!r} (status={au_status}).",
            platform="erg",
            hint="Verify the ID or NUM in active contests (`zakup-erg find`).",
        )
    print(json.dumps(matched[0], ensure_ascii=False))
