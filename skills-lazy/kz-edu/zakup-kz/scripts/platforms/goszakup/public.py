"""Public Goszakup (zakup.gov.kz) API, lot search, summaries, and workspace pruning."""

from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import shutil
import statistics
import sys
import time
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode
from urllib.request import urlopen

from zakup_core.errors import (
    CliUsageError,
    NotFoundError,
    PartialSearchFailureError,
    PortalParseError,
    ZakupError,
    classify_network_error,
)
from zakup_core.keywords import apply_keyword_filters, format_filter_summary
from zakup_core.workspace import (
    ALMATY,
    ANNOUNCEMENT_PREFIX_RE,
    LOT_NUMBER_RE,
    discover_workspace,
    state_dirs_for_read,
    tracked_lots,
    unique_dest,
    write_giveup_note,
)

ORIGIN = "https://zakup.gov.kz"
PUBLIC_API = f"{ORIGIN}/api/core/api/public"
WEBSITE_KEYWORDS = ("сайт", "620230.000.000003", "631112.000.000000", "информационной системы")
WEBSITE_NAME = re.compile(r"сайт|хостинг|интернет[- ]ресурс|\bweb\b", re.I)


def public_json(path):
    """Fetch JSON from zakup.gov.kz unified public API with retries."""
    last_error = None
    for timeout in (15, 30, 60):
        try:
            with urlopen(f"{PUBLIC_API}/{path}", timeout=timeout) as response:
                return json.load(response)
        except HTTPError as error:
            if error.code not in (429, 500, 502, 503, 504):
                raise classify_network_error(error, platform="goszakup") from error
            last_error = error
        except (URLError, TimeoutError, OSError) as error:
            last_error = error
        except ValueError as error:
            raise PortalParseError(
                f"Invalid JSON returned by zakup.gov.kz for {path}: {error}",
                platform="goszakup",
            ) from error
        time.sleep(2)
    raise classify_network_error(last_error, platform="goszakup") from last_error


def _dedupe_resolved_lots(lots):
    """Deduplicate search-index rows referring to the same announcement, preferring active rows."""
    ordered = sorted(lots, key=lambda lot: not bool((lot.get("status") or {}).get("is_active")))
    deduped = []
    seen_ann_ids = set()
    seen_ann_nums = set()
    for lot in ordered:
        ann_id = lot.get("announcement_id")
        ann_num = str(lot.get("announcement_number") or "").strip()
        if ann_id is not None and ann_id in seen_ann_ids:
            continue
        if ann_num and ann_num in seen_ann_nums:
            continue
        if ann_id is not None:
            seen_ann_ids.add(ann_id)
        if ann_num:
            seen_ann_nums.add(ann_num)
        deduped.append(lot)
    return deduped


def resolve_lot(lot_number, announcement=None):
    lot_number = lot_number.strip()
    announcement = announcement.strip() if announcement else None
    number, separator, _ = lot_number.upper().partition("-")
    if not re.fullmatch(r"[1-9][0-9]*", number):
        raise CliUsageError(
            "Use the lot number, for example 89253234-ЗЦП1.",
            platform="goszakup",
        )
    query = urlencode({"limit": 20, "q": lot_number})
    search = public_json(f"lots/?{query}")
    lots = [
        lot for lot in search["results"]
        if (
            lot["lot_number"].strip().upper() == lot_number.upper()
            if separator
            else lot["lot_number"].strip().partition("-")[0] == number
        )
    ]
    if announcement:
        lots = [lot for lot in lots if lot["announcement_number"].strip() == announcement]
    lots = _dedupe_resolved_lots(lots)
    if not announcement and len(lots) > 1:
        active = [lot for lot in lots if (lot.get("status") or {}).get("is_active")]
        if len(active) == 1:
            lots = active
    if len(lots) != 1 or search["next"]:
        if len(lots) > 1:
            anns = ", ".join(lot["announcement_number"].strip() for lot in lots)
            raise CliUsageError(
                f"Multiple announcements match {lot_number}: {anns}. Pass --announcement.",
                platform="goszakup",
                hint="Pass --announcement <ANN_NUMBER> to disambiguate.",
            )
        raise NotFoundError(
            f"Could not resolve a unique lot for {lot_number!r}.",
            platform="goszakup",
            hint="Use its full published lot number (e.g. 89253234-ЗЦП1).",
        )
    return lots[0]


def _parse_iso_almaty(value):
    dt = datetime.fromisoformat(value)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=ALMATY)
    return dt.astimezone(ALMATY)


def _lot_enstru_codes(lot):
    codes = []
    raw_key = lot.get("enstru_key")
    if isinstance(raw_key, str) and raw_key.strip():
        codes.append(raw_key.strip())
    raw_enstru = lot.get("enstru")
    if isinstance(raw_enstru, str) and raw_enstru.strip():
        codes.append(raw_enstru.strip())
    elif isinstance(raw_enstru, dict):
        code = raw_enstru.get("code")
        if isinstance(code, str) and code.strip():
            codes.append(code.strip())
    for item in lot.get("enstrus") or ():
        if isinstance(item, dict):
            code = item.get("code")
            if isinstance(code, str) and code.strip():
                codes.append(code.strip())
    return list(dict.fromkeys(codes))


def _extract_enstru(lot):
    codes = _lot_enstru_codes(lot)
    enstru_key = codes[0] if codes else None
    enstru_name = None
    for field in ("enstru_name", "enstru_name_ru", "enstru_name_kk"):
        val = lot.get(field)
        if isinstance(val, str) and val.strip():
            enstru_name = " ".join(val.split())
            break
    if enstru_name is None:
        raw_enstru = lot.get("enstru")
        if isinstance(raw_enstru, dict):
            for field in ("name_ru", "name", "name_kk"):
                val = raw_enstru.get(field)
                if isinstance(val, str) and val.strip():
                    enstru_name = " ".join(val.split())
                    break
    if enstru_name is None:
        enstrus = [item for item in (lot.get("enstrus") or ()) if isinstance(item, dict)]
        matched_entry = next(
            (item for item in enstrus if enstru_key and str(item.get("code") or "").strip() == enstru_key),
            enstrus[0] if enstrus else None,
        )
        if matched_entry:
            for field in ("name_ru", "name", "name_kk"):
                val = matched_entry.get(field)
                if isinstance(val, str) and val.strip():
                    enstru_name = " ".join(val.split())
                    break
    return enstru_key, enstru_name


def lot_summary(lot):
    deadline = lot["offer_end_date"]
    enstru_key, enstru_name = _extract_enstru(lot)
    summary = {
        "announcement": lot["announcement_number"].strip(),
        "lot": lot["lot_number"].strip(),
        "title": lot["announcement_name_ru"] or lot["name_ru"],
        "lot_title": lot.get("name_ru"),
        "lot_title_kk": lot.get("name_kk"),
        "enstru": enstru_key,
        "enstru_key": enstru_key,
        "buyer": ", ".join(customer["name_ru"] for customer in lot["customers"])
        or lot["organization_name"],
        "location": ", ".join(address["name_ru"] for address in lot["delivery_addresses"]),
        "budget_kzt": lot["total_price"],
        "method": lot["purchase_method_name"],
        "status": lot["status_name"],
        "deadline_almaty": _parse_iso_almaty(deadline).isoformat()
        if deadline else None,
        "url": f"{ORIGIN}/announcement/{lot['announcement_id']}#lot-{lot['id']}",
    }
    if enstru_name:
        summary["enstru_name"] = enstru_name
    return summary


def procurement_workspace():
    return discover_workspace()


def _extract_dir_lot_numbers(entry):
    found = []
    found.extend(LOT_NUMBER_RE.findall(entry.name.upper()))
    lot_json = entry / "lot.json"
    if lot_json.is_file():
        raw = lot_json.read_text(encoding="utf-8", errors="ignore")
        try:
            data = json.loads(raw)
            if isinstance(data, dict):
                for key in ("lot_number", "lot"):
                    val = data.get(key)
                    if isinstance(val, str):
                        found.extend(LOT_NUMBER_RE.findall(val.upper()))
        except ValueError:
            pass
        found.extend(LOT_NUMBER_RE.findall(raw.upper()))
    for md_file in sorted(entry.glob("*.md")):
        if md_file.is_file():
            found.extend(LOT_NUMBER_RE.findall(md_file.read_text(encoding="utf-8", errors="ignore").upper()))
    return list(dict.fromkeys(found))


def _lot_announcement_number(lot):
    ann_num = lot.get("announcement_number")
    if ann_num:
        return str(ann_num).strip()
    ann_obj = lot.get("announcement")
    if isinstance(ann_obj, dict) and ann_obj.get("number"):
        return str(ann_obj["number"]).strip()
    return ""


def _lot_status_info(lot):
    status_obj = lot.get("status") if isinstance(lot.get("status"), dict) else {}
    status_id = status_obj.get("id")
    status_name = (
        lot.get("status_name")
        or status_obj.get("name_ru")
        or status_obj.get("name")
        or (str(status_id) if status_id is not None else "unknown")
    )
    return status_id, status_name


def _parse_deadline(value):
    if not value:
        return None, None
    try:
        dt = datetime.fromisoformat(value)
    except (TypeError, ValueError):
        return None, None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=ALMATY)
    dt_almaty = dt.astimezone(ALMATY)
    return dt_almaty, dt_almaty.isoformat()


def _format_budget(value):
    if value is None:
        return "unknown"
    try:
        num = float(value)
    except (TypeError, ValueError):
        return str(value)
    return f"{int(num):,}" if num.is_integer() else f"{num:,.2f}"


def _build_giveup_details(lot_obj, fallback_lot):
    if lot_obj:
        customers = lot_obj.get("customers") or []
        buyer = ", ".join(c.get("name_ru", "") for c in customers if isinstance(c, dict) and c.get("name_ru"))
        buyer = buyer or lot_obj.get("organization_name") or ""
        title_or_buyer = lot_obj.get("announcement_name_ru") or lot_obj.get("name_ru") or buyer or "Lot"
        lot_str = (lot_obj.get("lot_number") or "").strip() or fallback_lot or "unknown"
        method = lot_obj.get("purchase_method_name") or "unknown"
        budget = _format_budget(lot_obj.get("total_price"))
        _, status_name = _lot_status_info(lot_obj)
        _, deadline_almaty = _parse_deadline(lot_obj.get("offer_end_date"))
        deadline_str = deadline_almaty or "unknown"
        ann_id = lot_obj.get("announcement_id")
        lot_id = lot_obj.get("id")
        url = f"{ORIGIN}/announcement/{ann_id}#lot-{lot_id}" if ann_id and lot_id else None
    else:
        title_or_buyer = None
        lot_str = fallback_lot or "unknown"
        method = "unknown"
        budget = "unknown"
        status_name = "not found"
        deadline_str = "unknown"
        url = None

    lines = [
        f"- Lot `{lot_str}` · {method} · budget `{budget} KZT`.",
        f"- Status — `{status_name}`.",
        f"- Bid deadline `{deadline_str}` (Almaty, UTC+5).",
    ]
    if url:
        lines.append(f"- Source · [Official announcement]({url})")
    return title_or_buyer, lines


def prune_selecting(workspace, *, now=None, dry_run=False, fetcher=public_json):
    """Move expired/invalid lot folders from 1_selecting/ (or selecting/) into 1_giveup/<folder>/."""
    result = {"moved": [], "kept": [], "errors": [], "dry_run": bool(dry_run)}
    if not workspace:
        return result
    workspace = Path(workspace)
    selecting_dirs = state_dirs_for_read(workspace, "1_selecting")
    if not selecting_dirs:
        return result

    if now is None:
        now_dt = datetime.now(ALMATY)
    elif now.tzinfo is None:
        now_dt = now.replace(tzinfo=ALMATY)
    else:
        now_dt = now.astimezone(ALMATY)

    giveup_dir = workspace / "1_giveup"

    for selecting_dir in selecting_dirs:
        for entry in sorted(selecting_dir.iterdir(), key=lambda p: p.name):
            if entry.name.startswith(".") or not entry.is_dir():
                continue
            match = ANNOUNCEMENT_PREFIX_RE.match(entry.name)
            if not match:
                continue
            ann = match.group(1)
            extracted_lots = _extract_dir_lot_numbers(entry)
            extracted_set = set(extracted_lots)
            fallback_lot = extracted_lots[0] if len(extracted_lots) == 1 else (
                ",".join(extracted_lots) if extracted_lots else None
            )

            matched = []
            try:
                if len(extracted_lots) == 1:
                    data = fetcher(f"lots/?limit=20&q={quote(extracted_lots[0])}")
                    results = data.get("results") or []
                    by_lot = [
                        lot for lot in results
                        if str(lot.get("lot_number") or "").strip().upper() in extracted_set
                    ]
                    by_lot_and_ann = [lot for lot in by_lot if _lot_announcement_number(lot) == ann]
                    matched = by_lot_and_ann or by_lot

                if not matched:
                    data = fetcher(f"lots/?limit=20&q={quote(ann)}")
                    results = data.get("results") or []
                    if extracted_set:
                        by_lot = [
                            lot for lot in results
                            if str(lot.get("lot_number") or "").strip().upper() in extracted_set
                        ]
                        matched = by_lot or [lot for lot in results if _lot_announcement_number(lot) == ann]
                    else:
                        matched = [lot for lot in results if _lot_announcement_number(lot) == ann]
            except (ZakupError, URLError, HTTPError, TimeoutError, OSError, RuntimeError, ValueError, TypeError) as exc:
                result["errors"].append({
                    "announcement": ann,
                    "lot": fallback_lot,
                    "dir": str(entry),
                    "dest": None,
                    "reason": f"error: {exc}",
                    "status": None,
                    "deadline_almaty": None,
                })
                continue

            if not matched:
                primary_lot = None
                primary_status = None
                primary_deadline = None
                reason = "invalid: not found on zakup.gov.kz"
                is_open = False
            else:
                open_lot = None
                open_status = None
                open_deadline = None
                for lot in matched:
                    status_id, status_name = _lot_status_info(lot)
                    end_dt, end_almaty = _parse_deadline(lot.get("offer_end_date"))
                    if status_id in (7, 9) and end_dt is not None and end_dt > now_dt:
                        open_lot = lot
                        open_status = status_name
                        open_deadline = end_almaty
                        break

                if open_lot is not None:
                    is_open = True
                    primary_lot = open_lot
                    primary_status = open_status
                    primary_deadline = open_deadline
                    reason = "open"
                else:
                    is_open = False
                    primary_lot = matched[0]
                    _, primary_status = _lot_status_info(primary_lot)
                    end_dt, primary_deadline = _parse_deadline(primary_lot.get("offer_end_date"))
                    if end_dt is not None and end_dt <= now_dt:
                        reason = f"expired: bid deadline passed ({primary_deadline})"
                        if primary_status:
                            reason = f"{reason} ({primary_status})"
                    else:
                        reason = f"invalid: status is {primary_status}"

            lot_label = (
                str(primary_lot.get("lot_number") or "").strip()
                if primary_lot and primary_lot.get("lot_number")
                else fallback_lot
            )

            if is_open:
                result["kept"].append({
                    "announcement": ann,
                    "lot": lot_label,
                    "dir": str(entry),
                    "dest": None,
                    "reason": reason,
                    "status": primary_status,
                    "deadline_almaty": primary_deadline,
                })
                continue

            dest = unique_dest(giveup_dir, entry.name)
            if not dry_run:
                giveup_dir.mkdir(parents=True, exist_ok=True)
                shutil.move(str(entry), str(dest))
                history_path = dest / "history.jsonl"
                if history_path.is_file():
                    record = {
                        "at": now_dt.isoformat(),
                        "from": "1_selecting",
                        "to": "1_giveup",
                        "evidence": reason,
                    }
                    with history_path.open("a", encoding="utf-8") as fh:
                        fh.write(json.dumps(record, ensure_ascii=False) + "\n")
                title_or_buyer, detail_lines = _build_giveup_details(primary_lot, fallback_lot)
                write_giveup_note(
                    dest,
                    title=f"{ann} · {title_or_buyer or entry.name}",
                    reason=f"auto-moved from `{selecting_dir.name}/` to `1_giveup/`: {reason}",
                    now=now_dt,
                    details_lines=detail_lines,
                )

            result["moved"].append({
                "announcement": ann,
                "lot": lot_label,
                "dir": str(entry),
                "dest": str(dest),
                "reason": reason,
                "status": primary_status,
                "deadline_almaty": primary_deadline,
            })

    return result


def open_lots(
    keyword,
    now,
    *,
    include_upcoming=False,
    all_systems=False,
    min_price=None,
):
    lots = []
    offset = 0
    status_in = "6__7__9" if include_upcoming else "7__9"
    system_in = "1__2__3__6__7" if all_systems else 1
    now_utc = now.astimezone(timezone.utc)
    while True:
        params = {
            "status_id__in": status_in,
            "system_id__in": system_in,
            "limit": 100,
            "offset": offset,
        }
        if keyword:
            params["q"] = keyword
        if include_upcoming:
            params["offer_end_date__gte"] = now_utc.isoformat()
        else:
            params["offer_start_date__lte"] = now_utc.isoformat()
            params["offer_end_date__gt"] = now_utc.isoformat()
        if min_price is not None:
            params["total_price__gte"] = min_price
        query = urlencode(params)
        data = public_json(f"lots/?{query}")
        lots.extend(data["results"])
        if not data["next"]:
            return lots
        if not data["results"]:
            raise PortalParseError("Empty page with a next link from zakup.gov.kz", platform="goszakup")
        offset += len(data["results"])


def find_lots(
    keywords,
    limit,
    workspace,
    new_only,
    max_budget,
    strict=False,
    per_keyword=False,
    stream=False,
    *,
    keyword_sets=None,
    no_filters=False,
    enstru_prefixes=None,
    min_price=None,
    include_upcoming=False,
    all_systems=False,
):
    if min_price is not None and max_budget is not None and min_price > max_budget:
        raise CliUsageError("--min-price cannot exceed --max-budget.", platform="goszakup")
    excluded_lots, excluded_announcements = tracked_lots(workspace, new_only)
    now = datetime.now(ALMATY)
    now_utc = now.astimezone(timezone.utc)
    clean_prefixes = list(dict.fromkeys(p.strip() for p in (enstru_prefixes or ()) if p and p.strip()))
    candidates = {}
    if keywords:
        queries = keywords
    elif clean_prefixes:
        queries = clean_prefixes
    else:
        queries = WEBSITE_KEYWORDS
    allowed_statuses = (6, 7, 9) if include_upcoming else (7, 9)
    matches_by_keyword = {}
    failures = []
    emitted = set()
    active_sets = [] if no_filters else list(keyword_sets or ())
    stream_filtered = []
    with ThreadPoolExecutor(max_workers=5) as pool:
        searches = {
            pool.submit(
                open_lots,
                keyword,
                now,
                include_upcoming=include_upcoming,
                all_systems=all_systems,
                min_price=min_price,
            ): keyword
            for keyword in dict.fromkeys(queries)
        }
        completed = as_completed(searches) if stream else searches
        for search in completed:
            keyword = searches[search]
            try:
                lots = search.result()
            except (ZakupError, URLError, TimeoutError, OSError) as error:
                failures.append(error)
                print(f"Search for {keyword!r} failed: {error}", file=sys.stderr)
                continue
            matches_by_keyword[keyword] = set()
            for lot in lots:
                status_id = (lot.get("status") or {}).get("id")
                if status_id not in allowed_statuses:
                    continue
                start, end = lot.get("offer_start_date"), lot.get("offer_end_date")
                if status_id == 6:
                    if end is not None and _parse_iso_almaty(end).astimezone(timezone.utc) < now_utc:
                        continue
                else:
                    if not start or not end:
                        continue
                    start_utc = _parse_iso_almaty(start).astimezone(timezone.utc)
                    end_utc = _parse_iso_almaty(end).astimezone(timezone.utc)
                    if not start_utc <= now_utc < end_utc:
                        continue
                if (lot["lot_number"].strip().upper() in excluded_lots
                        or lot["announcement_number"].strip() in excluded_announcements):
                    continue
                if min_price is not None and (
                    lot.get("total_price") is None or float(lot["total_price"]) < min_price
                ):
                    continue
                if max_budget is not None and (
                    lot.get("total_price") is None or float(lot["total_price"]) > max_budget
                ):
                    continue
                if clean_prefixes:
                    lot_codes = _lot_enstru_codes(lot)
                    if not any(code.startswith(prefix) for code in lot_codes for prefix in clean_prefixes):
                        continue
                if not keywords and not clean_prefixes and keyword == "информационной системы" and not (
                    WEBSITE_NAME.search(lot["announcement_name_ru"] or "")
                ):
                    continue
                if strict and keywords and not re.fullmatch(r"\d+(?:\.\d+)*", keyword):
                    title_words = set(re.findall(r"\w+", " ".join(
                        lot.get(field) or "" for field in
                        ("announcement_name_ru", "name_ru", "announcement_name_kk", "name_kk")
                    ).casefold()))
                    if not set(re.findall(r"\w+", keyword.casefold())) <= title_words:
                        continue
                summary = lot_summary(lot)
                if active_sets:
                    kept, dropped = apply_keyword_filters([summary], active_sets, now=now)
                    if dropped:
                        stream_filtered.extend(dropped)
                        continue
                matches_by_keyword[keyword].add(lot["id"])
                local = bool(re.search(r"\bг\.\s*Алматы\b", summary["location"], re.I))
                candidates[lot["id"]] = (
                    (not local, status_id != 9, summary["deadline_almaty"] or "9999-12-31T23:59:59+05:00"),
                    summary,
                )
            if stream:
                matches = sorted(matches_by_keyword[keyword], key=lambda key: candidates[key][0])[:limit]
                for key in matches:
                    if key not in emitted:
                        emitted.add(key)
                        print(json.dumps(candidates[key][1], ensure_ascii=False), flush=True)
                print(f"{keyword!r}: {len(matches)} results", file=sys.stderr, flush=True)
    if stream_filtered:
        print(format_filter_summary(stream_filtered), file=sys.stderr)
    if failures:
        print(f"Incomplete search: {len(failures)} of {len(searches)} queries failed.", file=sys.stderr)
        if len(failures) == len(searches):
            raise classify_network_error(failures[0], platform="goszakup")
    if per_keyword:
        selected = set()
        for matches in matches_by_keyword.values():
            selected.update(sorted(matches, key=lambda key: candidates[key][0])[:limit])
        ordered = sorted((candidates[key] for key in selected), key=lambda entry: entry[0])
    else:
        ordered = sorted(candidates.values(), key=lambda entry: entry[0])[:limit]
    if not ordered and not failures:
        statuses_label = "6/7/9" if include_upcoming else "7/9"
        print(
            f"No lots accepting bids match now (only statuses {statuses_label} with an open deadline are listed). "
            "Closed or expired lots are excluded; for state-company buyers try zakup.sk.kz.",
            file=sys.stderr,
        )
    if not stream:
        print(json.dumps([item for _, item in ordered], ensure_ascii=False))
    if failures:
        raise PartialSearchFailureError(
            f"Incomplete search: {len(failures)} of {len(searches)} queries failed.",
            platform="goszakup",
            details={"failed": len(failures), "total": len(searches)},
        )


# ---------------------------------------------------------------------------
# Historical price & competitor benchmark (#5)
# ---------------------------------------------------------------------------

def _to_number(value):
    if value is None or isinstance(value, bool):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _is_completed_or_awarded(lot):
    status_obj = lot.get("status") if isinstance(lot.get("status"), dict) else {}
    status_id = status_obj.get("id")
    is_active = status_obj.get("is_active")
    status_name = " ".join(
        str(val) for val in (
            lot.get("status_name"),
            lot.get("status_name_kk"),
            status_obj.get("name"),
            status_obj.get("name_ru"),
            status_obj.get("name_kk"),
        ) if val
    ).casefold().replace("ё", "е")
    if status_id in (6, 7, 9):
        return False
    if any(
        word in status_name
        for word in (
            "отменен",
            "не состоял",
            "черновик",
            "опубликован",
            "прием заявок",
            "рассмотрение",
            "подведение итогов",
            "приостановлен",
            "отказ от заключения",
            "уклонение",
            "өтпеді",
            "күші жойылды",
            "жарияланды",
            "қаралуда",
            "тоқтатылды",
            "бас тартылды",
        )
    ):
        return False
    if any(word in status_name for word in ("состоял", "договор", "исполнен", "завершен", "итог", "өтті", "шарт жасалды", "аяқталды")):
        return True
    if lot.get("results_publication_date"):
        return True
    for key in ("awarded_amount", "contract_sum", "win_sum", "fact_sum", "final_price"):
        if _to_number(lot.get(key)) is not None:
            return True
    return is_active is False


def _extract_winner_info(obj):
    """Extract (supplier_name, supplier_bin) from a winner/lot dict or string."""
    if not obj:
        return None, None
    if isinstance(obj, str):
        name = " ".join(obj.split())
        return (name or None), None
    if isinstance(obj, dict):
        raw_name = (
            obj.get("name_ru")
            or obj.get("name")
            or obj.get("supplier_name")
            or obj.get("full_name_ru")
            or obj.get("full_name")
            or obj.get("organization_name")
            or obj.get("name_kk")
            or obj.get("full_name_kk")
        )
        raw_bin = (
            obj.get("bin")
            or obj.get("iin")
            or obj.get("bin_iin")
            or obj.get("iin_bin")
            or obj.get("supplier_bin")
        )
        clean_name = " ".join(str(raw_name).split()) if raw_name is not None else ""
        clean_bin = str(raw_bin).strip() if raw_bin is not None else ""
        return (clean_name or None), (clean_bin or None)
    return None, None


def _extract_awarded_amount(lot):
    for key in (
        "awarded_amount",
        "contract_price_without_vat",
        "purchase_total_price_without_vat",
        "contract_sum",
        "win_sum",
        "final_price",
        "fact_sum",
        "contract_price",
    ):
        val = _to_number(lot.get(key))
        if val is not None:
            return val
    contract = lot.get("contract")
    if isinstance(contract, dict):
        for key in ("contract_price_without_vat", "contract_sum", "total_sum", "sum", "amount", "price"):
            val = _to_number(contract.get(key))
            if val is not None:
                return val
    return None


def _lot_matches(lot_ref, lot_id):
    if lot_ref is None or not lot_id:
        return True
    if isinstance(lot_ref, dict):
        return str(lot_ref.get("id") or "") == lot_id
    return str(lot_ref) == lot_id


def _enrich_from_announcement(lot, fetcher):
    """Best-effort fetch of winners/contracts for an announcement when public lot omits them."""
    ann_id = lot.get("announcement_id")
    lot_id = str(lot.get("id") or "")
    if not ann_id:
        return None, None, None
    winner_name, winner_bin, contract_sum = None, None, None
    try:
        winners_resp = fetcher(f"announcements/{ann_id}/winners/")
        rows = winners_resp.get("result") if isinstance(winners_resp, dict) else (
            winners_resp if isinstance(winners_resp, list) else []
        )
        for row in rows or []:
            if not isinstance(row, dict):
                continue
            if _lot_matches(row.get("lot"), lot_id):
                w_name, w_bin = _extract_winner_info(row.get("main_winner"))
                if w_name:
                    winner_name = w_name
                if w_bin:
                    winner_bin = w_bin
                if contract_sum is None:
                    for key in ("contract_sum", "awarded_amount", "win_sum", "price"):
                        val = _to_number(row.get(key))
                        if val is not None:
                            contract_sum = val
                            break
                if winner_name:
                    break
    except (ZakupError, URLError, HTTPError, TimeoutError, OSError, ValueError, TypeError, KeyError, AttributeError):
        pass

    if contract_sum is None or winner_name is None or winner_bin is None:
        try:
            contracts_resp = fetcher(f"announcements/{ann_id}/contracts/")
            c_rows = contracts_resp if isinstance(contracts_resp, list) else (
                contracts_resp.get("results") or contracts_resp.get("result") or []
                if isinstance(contracts_resp, dict) else []
            )
            matching = []
            for crow in c_rows:
                if not isinstance(crow, dict):
                    continue
                if not _lot_matches(crow.get("lot"), lot_id):
                    continue
                nested_c = crow.get("contract") if isinstance(crow.get("contract"), dict) else {}
                c_status_obj = nested_c.get("status") if isinstance(nested_c.get("status"), dict) else (
                    crow.get("status") if isinstance(crow.get("status"), dict) else {}
                )
                c_status = " ".join(
                    str(v) for v in (c_status_obj.get("name"), c_status_obj.get("name_ru"), c_status_obj.get("name_kk")) if v
                ).casefold().replace("ё", "е")
                is_cancelled = any(
                    w in c_status for w in ("расторгнут", "недействител", "не действител", "отменен")
                )
                matching.append((is_cancelled, crow, nested_c))
            # Prefer active/executed contracts over cancelled ones.
            matching.sort(key=lambda item: item[0])
            for _, crow, nested_c in matching:
                if contract_sum is None:
                    for key in (
                        "contract_price_without_vat",
                        "purchase_total_price_without_vat",
                        "contract_sum",
                        "total_sum",
                        "sum",
                        "amount",
                    ):
                        val = _to_number(crow.get(key))
                        if val is not None and val > 0:
                            contract_sum = val
                            break
                if not winner_name or not winner_bin:
                    c_name, c_bin = _extract_winner_info(
                        crow.get("supplier") or crow.get("winner") or nested_c.get("supplier_organization")
                    )
                    if c_name and not winner_name:
                        winner_name = c_name
                    if c_bin and not winner_bin:
                        winner_bin = c_bin
                if contract_sum is not None and winner_name and winner_bin:
                    break
        except (ZakupError, URLError, HTTPError, TimeoutError, OSError, ValueError, TypeError, KeyError, AttributeError):
            pass

    return winner_name, winner_bin, contract_sum


def benchmark_lots(*, tru=None, query=None, limit=20, fetcher=public_json, enrich=True):
    """Query completed/awarded Goszakup lots for historical price & competitor benchmarking."""
    tru_clean = (tru or "").strip()
    query_clean = (query or "").strip()
    if not tru_clean and not query_clean:
        raise CliUsageError(
            "Provide at least --tru <ENS-TRU-CODE> or --query <TEXT>.",
            platform="goszakup",
        )

    search_q = tru_clean or query_clean
    collected = []
    seen_ids = set()
    offset = 0
    max_pages = 5
    page_size = min(100, max(limit * 3, 40))

    for _ in range(max_pages):
        params = urlencode({
            "q": search_q,
            "system_id__in": 1,
            "limit": page_size,
            "offset": offset,
        })
        data = fetcher(f"lots/?{params}")
        results = data.get("results") or [] if isinstance(data, dict) else []
        if not results:
            break
        for lot in results:
            lot_id = lot.get("id")
            if lot_id in seen_ids:
                continue
            seen_ids.add(lot_id)
            if not _is_completed_or_awarded(lot):
                continue
            if tru_clean and query_clean:
                haystack = " ".join(
                    str(lot.get(k) or "")
                    for k in ("announcement_name_ru", "name_ru", "name_kk", "announcement_name_kk")
                ).casefold()
                if query_clean.casefold() not in haystack:
                    continue
            collected.append(lot)
            if len(collected) >= limit:
                break
        if len(collected) >= limit or not (isinstance(data, dict) and data.get("next")):
            break
        offset += len(results)

    rows = []
    discounts = []
    planned_values = []
    winner_counts = Counter()
    winner_bins = {}

    for lot in collected:
        planned = _to_number(lot.get("total_price") if "total_price" in lot else lot.get("planned_amount"))
        awarded = _extract_awarded_amount(lot)
        winner_name, winner_bin = _extract_winner_info(
            lot.get("main_winner") or lot.get("winner") or lot.get("winner_name") or lot.get("supplier_name")
        )
        if enrich and (winner_name is None or awarded is None) and lot.get("announcement_id"):
            e_name, e_bin, e_sum = _enrich_from_announcement(lot, fetcher)
            if winner_name is None and e_name:
                winner_name = e_name
            if winner_bin is None and e_bin:
                winner_bin = e_bin
            if awarded is None and e_sum is not None:
                awarded = e_sum

        discount_pct = None
        if planned is not None and planned > 0:
            planned_values.append(planned)
            if awarded is not None and awarded >= 0:
                discount_pct = round((planned - awarded) / planned * 100.0, 2)
                discounts.append(discount_pct)

        if winner_name:
            winner_counts[winner_name] += 1
            if winner_bin and winner_name not in winner_bins:
                winner_bins[winner_name] = winner_bin

        customers = lot.get("customers") or []
        buyer = ", ".join(c.get("name_ru", "") for c in customers if isinstance(c, dict) and c.get("name_ru"))
        buyer = buyer or lot.get("organization_name") or ""
        ann_id = lot.get("announcement_id")
        lot_id = lot.get("id")
        rows.append({
            "announcement": str(lot.get("announcement_number") or "").strip(),
            "lot": str(lot.get("lot_number") or "").strip(),
            "title": lot.get("announcement_name_ru") or lot.get("name_ru") or "",
            "buyer": buyer,
            "method": lot.get("purchase_method_name") or "",
            "status": lot.get("status_name") or "",
            "results_publication_date": lot.get("results_publication_date"),
            "planned_amount": planned,
            "awarded_amount": awarded,
            "discount_pct": discount_pct,
            "winner": winner_name,
            "winner_bin": winner_bin,
            "url": f"{ORIGIN}/announcement/{ann_id}#lot-{lot_id}" if ann_id and lot_id else None,
        })

    top_winners = [
        {"supplier": name, "wins": count, "bin": winner_bins.get(name)}
        for name, count in winner_counts.most_common(10)
    ]

    notes = []
    if not rows:
        notes.append("No completed/awarded lots found matching the specified criteria.")
    else:
        if not discounts:
            notes.append("Public API omitted awarded_amount/contract_sum for these lots; discount stats unavailable.")
        if not top_winners:
            notes.append("Public API omitted winner fields for these lots; frequent winning suppliers unavailable.")

    return {
        "platform": "goszakup",
        "tru": tru_clean or None,
        "query": query_clean or None,
        "limit": limit,
        "count_total": len(rows),
        "count_with_awarded": len(discounts),
        "discount_stats": {
            "min_pct": round(min(discounts), 2) if discounts else None,
            "median_pct": round(statistics.median(discounts), 2) if discounts else None,
            "mean_pct": round(statistics.mean(discounts), 2) if discounts else None,
            "max_pct": round(max(discounts), 2) if discounts else None,
        },
        "planned_amount_stats": {
            "median_kzt": round(statistics.median(planned_values), 2) if planned_values else None,
            "mean_kzt": round(statistics.mean(planned_values), 2) if planned_values else None,
        },
        "top_winners": top_winners,
        "notes": notes,
        "lots": rows,
    }


def format_benchmark_report(report):
    """Format benchmark_lots() report for human-readable terminal output."""
    criteria = []
    if report.get("tru"):
        criteria.append(f"TRU={report['tru']}")
    if report.get("query"):
        criteria.append(f"query={report['query']!r}")
    ds = report["discount_stats"]
    lines = [
        f"Benchmark ({', '.join(criteria)}): {report['count_total']} completed lot(s), "
        f"{report['count_with_awarded']} with awarded sum",
    ]
    if report["count_with_awarded"]:
        lines.append(
            f"Discount %: min={ds['min_pct']}%, median={ds['median_pct']}%, "
            f"mean={ds['mean_pct']}%, max={ds['max_pct']}%"
        )
    if report["top_winners"]:
        lines.append("Frequent winning suppliers:")
        for w in report["top_winners"]:
            bin_str = f" (BIN {w['bin']})" if w.get("bin") else ""
            lines.append(f"  - {w['supplier']}{bin_str}: {w['wins']} win(s)")
    for note in report.get("notes") or []:
        lines.append(f"Note: {note}")
    return "\n".join(lines)
