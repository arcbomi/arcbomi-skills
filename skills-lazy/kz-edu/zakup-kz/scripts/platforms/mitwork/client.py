"""Public Mitwork (eep.mitwork.kz) HTML lot search and detail parser."""

from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from html.parser import HTMLParser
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
    PartialSearchFailureError,
    PortalParseError,
    ZakupError,
    classify_network_error,
)
from zakup_core.keywords import apply_keyword_filters, format_filter_summary
from zakup_core.workspace import ALMATY, state_dirs_for_read, tracked_lots

ORIGIN = "https://eep.mitwork.kz"
DEFAULT_LOT_STATUS = "5"  # Опубликован (active)
HEADERS = {
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "User-Agent": (
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    ),
}
LOT_ID_RE = re.compile(r"/ru/publics/lot/([0-9]+)", re.I)
PAGE_PARAM_RE = re.compile(r"[?&]page=([0-9]+)")
DT_EXTRACT_RE = re.compile(r"(\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}(?::\d{2})?|\d{2}\.\d{2}\.\d{4}(?:\s+\d{2}:\d{2}(?::\d{2})?)?)")
AMOUNT_NUM_RE = re.compile(r"([0-9][0-9\s\xa0]*(?:[.,][0-9]+)?)")


def lot_url(lot_id):
    return f"{ORIGIN}/ru/publics/lot/{lot_id}"


def search_url(query="", *, lot_status=DEFAULT_LOT_STATUS, all_statuses=False, page=1, per_page=50):
    params = []
    if query:
        params.append(("filter[search]", str(query)))
    if not all_statuses and lot_status is not None and str(lot_status) != "":
        params.append(("filter[lot_status]", str(lot_status)))
    if page and int(page) > 1:
        params.append(("page", str(page)))
    if per_page:
        params.append(("per-page", str(per_page)))
    qs = urlencode(params)
    return f"{ORIGIN}/ru/publics/lots?{qs}" if qs else f"{ORIGIN}/ru/publics/lots"


def fetch_html(url):
    last_error = None
    for timeout in (15, 30, 60):
        try:
            request = Request(url, headers=HEADERS)
            with urlopen(request, timeout=timeout) as response:
                return response.read().decode("utf-8", errors="replace")
        except HTTPError as error:
            if error.code not in (429, 500, 502, 503, 504):
                raise classify_network_error(error, platform="mitwork") from error
            last_error = error
        except (URLError, TimeoutError, HTTPException, OSError) as error:
            last_error = error
        time.sleep(2)
    raise classify_network_error(last_error, platform="mitwork") from last_error


def parse_amount(raw):
    text = str(raw or "").replace("\xa0", " ").strip()
    if not text:
        return None
    # Prefer value after '=' if present (e.g. "16 475 000,00 KZT x 1 = 16 475 000,00 KZT")
    if "=" in text:
        text = text.rsplit("=", 1)[-1].strip()
    match = AMOUNT_NUM_RE.search(text)
    if not match:
        return None
    num = re.sub(r"\s+", "", match.group(1)).replace(",", ".")
    try:
        return float(num)
    except ValueError:
        return None


def parse_almaty_dt(raw):
    text = " ".join(str(raw or "").split())
    if not text:
        return None
    match = DT_EXTRACT_RE.search(text)
    candidate = match.group(1) if match else text
    for fmt in (
        "%Y-%m-%d %H:%M:%S",
        "%Y-%m-%d %H:%M",
        "%d.%m.%Y %H:%M:%S",
        "%d.%m.%Y %H:%M",
        "%d.%m.%Y",
    ):
        try:
            return datetime.strptime(candidate, fmt).replace(tzinfo=ALMATY).isoformat()
        except ValueError:
            continue
    return None


class _LotsListParser(HTMLParser):
    """Parse lot rows and pagination from eep.mitwork.kz/ru/publics/lots."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.found_table = False
        self.in_table = False
        self.in_tbody = False
        self.in_tr = False
        self.in_td = False
        self.in_label_span = False
        self.in_pagination = False

        self.rows = []
        self.current_row_key = None
        self.current_cells = []
        self.current_cell_parts = []
        self.current_cell_links = []
        self.current_cell_labels = []
        self.max_page = 1

    def handle_starttag(self, tag, attrs):
        attr_map = dict(attrs)
        cls = (attr_map.get("class") or "").split()

        if tag == "ul" and "pagination" in cls:
            self.in_pagination = True
            return
        if self.in_pagination and tag == "a":
            href = attr_map.get("href") or ""
            match = PAGE_PARAM_RE.search(href)
            if match:
                self.max_page = max(self.max_page, int(match.group(1)))
            return

        if tag == "table" and not self.in_table and "table-bordered" in cls:
            self.found_table = True
            self.in_table = True
            return
        if not self.in_table:
            return
        if tag == "tbody":
            self.in_tbody = True
        elif self.in_tbody and tag == "tr":
            if "item" in cls or attr_map.get("data-key"):
                self.in_tr = True
                self.current_row_key = attr_map.get("data-key")
                self.current_cells = []
        elif self.in_tr and tag == "td":
            self.in_td = True
            self.current_cell_parts = []
            self.current_cell_links = []
            self.current_cell_labels = []
        elif self.in_td and tag == "a":
            self.current_cell_links.append({
                "href": attr_map.get("href") or "",
                "title": attr_map.get("title") or "",
            })
        elif self.in_td and tag == "span" and "label" in cls:
            self.in_label_span = True

    def handle_endtag(self, tag):
        if tag == "ul" and self.in_pagination:
            self.in_pagination = False
            return
        if not self.in_table:
            return
        if tag == "table":
            self.in_table = False
            self.in_tbody = False
            self.in_tr = False
            self.in_td = False
        elif tag == "tbody":
            self.in_tbody = False
        elif tag == "tr" and self.in_tr:
            self.in_tr = False
            if self.current_cells:
                self.rows.append((self.current_row_key, self.current_cells))
            self.current_cells = []
            self.current_row_key = None
        elif tag == "td" and self.in_td:
            self.in_td = False
            self.in_label_span = False
            text = " ".join("".join(self.current_cell_parts).split())
            self.current_cells.append({
                "text": text,
                "links": self.current_cell_links,
                "labels": [lbl for lbl in self.current_cell_labels if lbl],
            })
        elif tag == "span" and self.in_label_span:
            self.in_label_span = False

    def handle_data(self, data):
        if self.in_td:
            if self.in_label_span:
                cleaned = " ".join(data.split())
                if cleaned:
                    self.current_cell_labels.append(cleaned)
            else:
                self.current_cell_parts.append(data)


def parse_listing_html(html_text):
    parser = _LotsListParser()
    parser.feed(html_text)
    parser.close()
    if not parser.found_table:
        # Empty search results page on Mitwork may still have grid-view or empty table;
        # raise PortalParseError only if the page doesn't look like Mitwork public lots at all.
        if "publics/lots" not in html_text and "Ничего не найдено" not in html_text and "table-bordered" not in html_text:
            raise PortalParseError(
                "Mitwork lots table not found (unexpected or error page).",
                platform="mitwork",
            )
        return [], 1

    items = []
    for row_key, cells in parser.rows:
        if len(cells) < 5:
            continue
        lot_id = None
        for link in cells[1]["links"]:
            m = LOT_ID_RE.search(link["href"])
            if m:
                lot_id = m.group(1)
                break
        if not lot_id:
            raw_id = re.sub(r"\D+", "", cells[0]["text"] or str(row_key or ""))
            lot_id = raw_id
        if not lot_id:
            continue

        title = cells[1]["text"]
        enstru = cells[1]["labels"][0] if cells[1]["labels"] else None
        description = cells[2]["text"] if len(cells) > 2 else ""
        amount = parse_amount(cells[3]["text"]) if len(cells) > 3 else None

        customer_cell = cells[4]
        customer_bin = None
        customer_name = customer_cell["text"]
        for link in customer_cell["links"]:
            if link["title"]:
                customer_name = " ".join(link["title"].split())
                break
        bin_match = re.search(r"\b(\d{12})\b", customer_cell["text"])
        if bin_match:
            customer_bin = bin_match.group(1)

        status = cells[5]["text"] if len(cells) > 5 else ""

        items.append({
            "platform": "mitwork",
            "id": lot_id,
            "announcement": lot_id,
            "lot": lot_id,
            "title": title,
            "description": description,
            "enstru": enstru,
            "customer": customer_name,
            "customer_bin": customer_bin,
            "buyer": customer_name,
            "amount": amount,
            "budget_kzt": amount,
            "status": status,
            "deadline": None,
            "deadline_almaty": None,
            "url": lot_url(lot_id),
            "matched_keywords": [],
        })
    return items, parser.max_page


class _LotDetailParser(HTMLParser):
    """Parse detail-view key/value tables and document/location tables on /ru/publics/lot/<id>."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.found_detail = False
        self.in_table = False
        self.is_detail_table = False
        self.in_tr = False
        self.in_th = False
        self.in_td = False
        self.th_parts = []
        self.td_parts = []
        self.td_links = []
        self.row_headers = []
        self.row_cells = []
        self.table_headers = []

        self.fields = {}
        self.documents = []
        self.locations = []

    def handle_starttag(self, tag, attrs):
        attr_map = dict(attrs)
        cls = (attr_map.get("class") or "").split()
        if tag == "table" and not self.in_table:
            if "detail-view" in cls:
                self.found_detail = True
                self.in_table = True
                self.is_detail_table = True
                self.table_headers = []
            elif "table-bordered" in cls:
                self.in_table = True
                self.is_detail_table = False
                self.table_headers = []
            return
        if not self.in_table:
            return
        if tag == "tr":
            self.in_tr = True
            self.th_parts = []
            self.td_parts = []
            self.td_links = []
            self.row_headers = []
            self.row_cells = []
        elif self.in_tr and tag == "th":
            self.in_th = True
            self.th_parts = []
        elif self.in_tr and tag == "td":
            self.in_td = True
            self.td_parts = []
            self.td_links = []
        elif self.in_td and tag == "a":
            href = attr_map.get("href") or ""
            if href:
                self.td_links.append(href)

    def handle_endtag(self, tag):
        if not self.in_table:
            return
        if tag == "table":
            self.in_table = False
            self.is_detail_table = False
            self.in_tr = False
            self.in_th = False
            self.in_td = False
            self.table_headers = []
        elif tag == "th" and self.in_th:
            self.in_th = False
            text = " ".join("".join(self.th_parts).split())
            self.row_headers.append(text)
        elif tag == "td" and self.in_td:
            self.in_td = False
            text = " ".join("".join(self.td_parts).split())
            self.row_cells.append({"text": text, "links": list(self.td_links)})
        elif tag == "tr" and self.in_tr:
            self.in_tr = False
            if self.is_detail_table:
                if self.row_headers and self.row_cells:
                    key = self.row_headers[0]
                    val = self.row_cells[0]["text"]
                    if key and key not in self.fields:
                        self.fields[key] = val
            else:
                if self.row_headers and not self.row_cells:
                    self.table_headers = list(self.row_headers)
                elif self.row_cells:
                    hdrs = " ".join(self.table_headers).lower()
                    if "документ" in hdrs and len(self.row_cells) >= 2:
                        dl_url = ""
                        for cell in reversed(self.row_cells):
                            for href in cell["links"]:
                                if "/files/download/" in href or "/files/show/" in href:
                                    dl_url = href if href.startswith("http") else f"{ORIGIN}{href}"
                                    break
                            if dl_url:
                                break
                        self.documents.append({
                            "category": self.row_cells[0]["text"],
                            "name": self.row_cells[1]["text"],
                            "size": self.row_cells[2]["text"] if len(self.row_cells) > 2 else "",
                            "url": dl_url,
                        })
                    elif "место поставки" in hdrs and len(self.row_cells) >= 2:
                        self.locations.append(self.row_cells[1]["text"])

    def handle_data(self, data):
        if self.in_th:
            self.th_parts.append(data)
        elif self.in_td:
            self.td_parts.append(data)


def parse_detail_html(html_text, lot_id):
    parser = _LotDetailParser()
    parser.feed(html_text)
    parser.close()
    if not parser.found_detail:
        raise PortalParseError(
            f"Mitwork lot detail table not found for lot {lot_id}.",
            platform="mitwork",
        )
    f = parser.fields
    title = f.get("Наименование на русском языке") or f.get("Наименование на государственном языке") or ""
    amount = parse_amount(f.get("Расчет полной стоимости") or f.get("Сумма") or "")
    customer = f.get("Заказчик") or f.get("Организатор") or ""
    deadline = parse_almaty_dt(f.get("Дата окончания приема заявок"))
    start_date = parse_almaty_dt(f.get("Дата начала приема заявок"))
    enstru = f.get("Код КТРУ") or f.get("Код ЕНС ТРУ") or None

    return {
        "platform": "mitwork",
        "id": str(lot_id),
        "announcement": str(lot_id),
        "lot": str(lot_id),
        "title": title,
        "title_kk": f.get("Наименование на государственном языке"),
        "description": f.get("Описание на русском языке") or f.get("Дополнительная характеристика") or "",
        "enstru": enstru,
        "customer": customer,
        "buyer": customer,
        "amount": amount,
        "budget_kzt": amount,
        "status": f.get("Статус") or "",
        "method": f.get("Способ закупки") or "",
        "start_date": start_date,
        "deadline": deadline,
        "deadline_almaty": deadline,
        "delivery_terms": f.get("Срок поставки на русском языке") or "",
        "location": "; ".join(parser.locations),
        "documents": parser.documents,
        "url": lot_url(lot_id),
    }


def tracked_mitwork(workspace, include_selecting):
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


def open_lots(keyword, *, lot_status=DEFAULT_LOT_STATUS, all_statuses=False, per_page=50, max_pages=5):
    items = []
    seen = set()
    page = 1
    while page <= max_pages:
        url = search_url(
            keyword,
            lot_status=lot_status,
            all_statuses=all_statuses,
            page=page,
            per_page=per_page,
        )
        html_text = fetch_html(url)
        page_items, max_page = parse_listing_html(html_text)
        if not page_items:
            break
        added = 0
        for item in page_items:
            if item["id"] not in seen:
                seen.add(item["id"])
                items.append(item)
                added += 1
        if added == 0 or page >= max_page:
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
    lot_status=DEFAULT_LOT_STATUS,
    all_statuses=False,
    strict=False,
    per_keyword=False,
    stream=False,
    keyword_sets=None,
    no_filters=False,
):
    excluded_lots, excluded_announcements = tracked_mitwork(workspace, new_only)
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
                open_lots,
                keyword,
                lot_status=lot_status,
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
                if item["id"] in excluded_lots or item["announcement"] in excluded_announcements:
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
                matches_by_keyword[keyword].add(item["id"])
                # Sort newest/highest lot ID first when deadline isn't in listing
                sort_key = (-int(item["id"]) if item["id"].isdigit() else 0, item["id"])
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
            raise classify_network_error(failures[0], platform="mitwork")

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
        print("No eep.mitwork.kz lots match.", file=sys.stderr)
    if not stream:
        print(json.dumps([item for _, item in ordered], ensure_ascii=False))
    if failures:
        raise PartialSearchFailureError(
            f"Incomplete search: {len(failures)} of {len(searches)} queries failed.",
            platform="mitwork",
            details={"failed": len(failures), "total": len(searches)},
        )


def _normalize_lot_id(identifier):
    raw = str(identifier or "").strip()
    m = LOT_ID_RE.search(raw)
    if m:
        return m.group(1)
    if re.fullmatch(r"[1-9][0-9]*", raw):
        return raw
    raise ValueError("Use a numeric Mitwork lot ID or eep.mitwork.kz/ru/publics/lot/<ID> URL.")


def brief_lot(identifier):
    lot_id = _normalize_lot_id(identifier)
    html_text = fetch_html(lot_url(lot_id))
    result = parse_detail_html(html_text, lot_id)
    print(json.dumps(result, ensure_ascii=False))
