"""Public Goszakup API, lot search and summaries."""
import json
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import urlopen
from zoneinfo import ZoneInfo

ORIGIN = "https://zakup.gov.kz"
PUBLIC_API = f"{ORIGIN}/api/core/api/public"
ALMATY = ZoneInfo("Asia/Almaty")
WEBSITE_KEYWORDS = ("сайт", "620230.000.000003", "631112.000.000000", "информационной системы")
WEBSITE_NAME = re.compile(r"сайт|хостинг|интернет[- ]ресурс|\bweb\b", re.I)


def public_json(path):
    # The public API is intermittently slow (timeouts/503), so retry with growing waits.
    last_error = None
    for timeout in (15, 30, 60):
        try:
            with urlopen(f"{PUBLIC_API}/{path}", timeout=timeout) as response:
                return json.load(response)
        except HTTPError as error:
            if error.code not in (429, 500, 502, 503, 504):
                raise
            last_error = error
        except (URLError, TimeoutError) as error:
            last_error = error
        time.sleep(2)
    raise last_error


def resolve_lot(lot_number, announcement=None):
    lot_number = lot_number.strip()
    announcement = announcement.strip() if announcement else None
    number, separator, _ = lot_number.upper().partition("-")
    if not re.fullmatch(r"[1-9][0-9]*", number):
        sys.exit("Use the lot number, for example 89253234-ЗЦП1.")
    query = urlencode({"limit": 20, "q": lot_number})
    search = public_json(f"lots/?{query}")
    lots = [lot for lot in search["results"] if (
        lot["lot_number"].strip().upper() == lot_number.upper() if separator else
        lot["lot_number"].strip().partition("-")[0] == number
    )]
    if announcement:
        lots = [lot for lot in lots if lot["announcement_number"].strip() == announcement]
    elif len(lots) > 1:
        active = [lot for lot in lots if (lot.get("status") or {}).get("is_active")]
        if len(active) == 1:
            lots = active
    if len(lots) != 1 or search["next"]:
        if len(lots) > 1:
            anns = ", ".join(lot["announcement_number"].strip() for lot in lots)
            sys.exit(f"Multiple announcements match {lot_number}: {anns}. Pass --announcement.")
        sys.exit("Could not resolve a unique lot. Use its full published number.")
    return lots[0]


def lot_summary(lot):
    deadline = lot["offer_end_date"]
    return {
        "announcement": lot["announcement_number"].strip(),
        "lot": lot["lot_number"].strip(),
        "title": lot["announcement_name_ru"] or lot["name_ru"],
        "lot_title": lot.get("name_ru"),
        "lot_title_kk": lot.get("name_kk"),
        "buyer": ", ".join(customer["name_ru"] for customer in lot["customers"])
        or lot["organization_name"],
        "location": ", ".join(address["name_ru"] for address in lot["delivery_addresses"]),
        "budget_kzt": lot["total_price"],
        "method": lot["purchase_method_name"],
        "status": lot["status_name"],
        "deadline_almaty": datetime.fromisoformat(deadline).astimezone(ALMATY).isoformat()
        if deadline else None,
        "url": f"{ORIGIN}/announcement/{lot['announcement_id']}#lot-{lot['id']}",
    }


WORKSPACE_MARKERS = ("selecting", "lost", "giveup", "review")


def procurement_workspace():
    current = Path.cwd()
    for directory in (current, *current.parents):
        if any((directory / name).is_dir() for name in WORKSPACE_MARKERS):
            return directory
    default = Path.home() / "zakup"
    return default if default.is_dir() else None


def tracked_lots(workspace, include_selecting):
    lots, announcements = set(), set()
    if not workspace or not workspace.is_dir():
        return lots, announcements
    for record in (workspace / "giveup").glob("*.md"):
        if not record.is_file():
            continue
        numbers = re.findall(r"\b[0-9]+-[A-ZА-Я]+[0-9]+\b", record.read_text(encoding="utf-8", errors="ignore").upper())
        lots.update(numbers)
        if not numbers and re.fullmatch(r"[0-9]+-[0-9]+", record.stem):
            announcements.add(record.stem)
    directories = [workspace / "lost"]
    if include_selecting:
        directories.extend([workspace / "selecting", workspace])
    for directory in directories:
        for entry in directory.glob("*/"):
            match = re.match(r"^([0-9]+-[0-9]+)", entry.name)
            if match:
                announcements.add(match.group(1))
    return lots, announcements


def open_lots(keyword, now):
    lots = []
    offset = 0
    while True:
        query = urlencode({"q": keyword, "status_id__in": "7__9", "system_id__in": 1,
                           "offer_start_date__lte": now.isoformat(), "offer_end_date__gt": now.isoformat(),
                           "limit": 100, "offset": offset})
        data = public_json(f"lots/?{query}")
        lots.extend(data["results"])
        if not data["next"]:
            return lots
        if not data["results"]:
            raise ValueError("empty page with a next link")
        offset += len(data["results"])


def find_lots(keywords, limit, workspace, new_only, max_budget, strict=False, per_keyword=False, stream=False):
    excluded_lots, excluded_announcements = tracked_lots(workspace, new_only)
    now = datetime.now(ALMATY)
    candidates = {}
    queries = keywords or WEBSITE_KEYWORDS
    matches_by_keyword = {}
    failures = []
    emitted = set()
    with ThreadPoolExecutor(max_workers=5) as pool:
        searches = {pool.submit(open_lots, keyword, now): keyword for keyword in dict.fromkeys(queries)}
        completed = as_completed(searches) if stream else searches
        for search in completed:
            keyword = searches[search]
            try:
                lots = search.result()
            except (URLError, TimeoutError) as error:
                failures.append(error)
                print(f"Search for {keyword!r} failed: {error}", file=sys.stderr)
                continue
            matches_by_keyword[keyword] = set()
            for lot in lots:
                start, end = lot["offer_start_date"], lot["offer_end_date"]
                if not start or not end or lot["status"]["id"] not in (7, 9):
                    continue
                if not datetime.fromisoformat(start) <= now < datetime.fromisoformat(end):
                    continue
                if (lot["lot_number"].strip().upper() in excluded_lots
                        or lot["announcement_number"].strip() in excluded_announcements):
                    continue
                if max_budget is not None and (
                    lot["total_price"] is None or float(lot["total_price"]) > max_budget
                ):
                    continue
                if not keywords and keyword == "информационной системы" and not (
                    WEBSITE_NAME.search(lot["announcement_name_ru"] or "")
                ):
                    continue
                if strict and keywords and not re.fullmatch(r"\d{6}\.\d{3}\.\d{6}", keyword):
                    title_words = set(re.findall(r"\w+", " ".join(
                        lot.get(field) or "" for field in
                        ("announcement_name_ru", "name_ru", "announcement_name_kk", "name_kk")
                    ).casefold()))
                    if not set(re.findall(r"\w+", keyword.casefold())) <= title_words:
                        continue
                matches_by_keyword[keyword].add(lot["id"])
                summary = lot_summary(lot)
                local = bool(re.search(r"\bг\.\s*Алматы\b", summary["location"], re.I))
                candidates[lot["id"]] = ((not local, lot["status"]["id"] != 9,
                                          summary["deadline_almaty"]), summary)
            if stream:
                matches = sorted(matches_by_keyword[keyword], key=lambda key: candidates[key][0])[:limit]
                for key in matches:
                    if key not in emitted:
                        emitted.add(key)
                        print(json.dumps(candidates[key][1], ensure_ascii=False), flush=True)
                print(f"{keyword!r}: {len(matches)} results", file=sys.stderr, flush=True)
    if failures:
        print(f"Incomplete search: {len(failures)} of {len(searches)} queries failed.", file=sys.stderr)
        if len(failures) == len(searches):
            raise failures[0]
    if per_keyword:
        selected = set()
        for matches in matches_by_keyword.values():
            selected.update(sorted(matches, key=lambda key: candidates[key][0])[:limit])
        ordered = sorted((candidates[key] for key in selected), key=lambda entry: entry[0])
    else:
        ordered = sorted(candidates.values(), key=lambda entry: entry[0])[:limit]
    if not ordered and not failures:
        print("No lots accepting bids match now (only statuses 7/9 with an open deadline are listed). "
              "Closed or expired lots are excluded; for state-company buyers try zakup.sk.kz.",
              file=sys.stderr)
    if not stream:
        print(json.dumps([item for _, item in ordered], ensure_ascii=False))
    if failures:
        sys.exit(2)
