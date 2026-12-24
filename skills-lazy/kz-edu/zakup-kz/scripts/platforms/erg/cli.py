"""Standalone CLI for ERG (torgi.erg.kz)."""

import argparse
from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import sys
from urllib.error import URLError

from platforms.erg.client import (
    ACTIVE_STATUS,
    brief_auction,
    find_lots,
    search_url,
)
from zakup_core.errors import (
    PortalParseError,
    WorkspaceConfigError,
    ZakupArgumentParser,
    ZakupError,
    classify_network_error,
    handle_cli_error,
)
from zakup_core.keywords import format_scan_docs_report, resolve_workspace_keywords, scan_docs
from zakup_core.workspace import (
    STATE_CHOICES,
    list_records,
    move_record,
    resolve_workspace,
    save_candidates,
)


def positive_limit(value):
    if not value.isascii() or not value.isdigit() or len(value) > 3 or not 1 <= int(value) <= 100:
        raise argparse.ArgumentTypeError("expected a value from 1 to 100")
    return int(value)


def build_parser():
    common = ZakupArgumentParser(add_help=False, platform="erg")
    common.add_argument("--json", dest="json_output", action="store_true", help="output structured JSON")

    parser = ZakupArgumentParser(
        prog="zakup-erg",
        description="ERG (torgi.erg.kz) corporate procurement CLI.",
        platform="erg",
    )
    parser.add_argument("--json", dest="json_output", action="store_true", help="output structured JSON")
    commands = parser.add_subparsers(dest="command", required=True)

    search = commands.add_parser("search", parents=[common], help="print the ERG GetAuctions API URL")
    search.add_argument("query", nargs="?", default="", help="EstmcPosName keyword")

    find = commands.add_parser("find", parents=[common], help="search active ERG auctions (AuStatus=4)")
    find.add_argument("keywords", nargs="*", help="search terms (EstmcPosName)")
    find.add_argument("--keywords", dest="keyword_sets", action="append", default=[], help="load keywords/<NAME>.yaml")
    find.add_argument("--group", dest="keyword_groups", action="append", default=[], help="load keywords/groups/<NAME>.yaml")
    find.add_argument("--limit", type=positive_limit, default=10)
    find.add_argument("--workspace", type=Path, default=None)
    find.add_argument("--per-keyword", action="store_true")
    find.add_argument("--stream", action="store_true")
    find.add_argument("--strict", action="store_true")
    find.add_argument("--new", action="store_true")
    find.add_argument("--no-filters", action="store_true", help="bypass keyword YAML filters: rules")

    brief = commands.add_parser("brief", parents=[common], help="show ERG auction details by ID or NUM")
    brief.add_argument("identifier", help="auction ID (e.g. 629711) or NUM (e.g. T/55143/21/12/26)")

    discover = commands.add_parser("discover", parents=[common], help="search ERG and save candidates to 1_selecting/")
    discover.add_argument("--workspace", type=Path, default=None)
    discover.add_argument("--keyword", action="append", default=[])
    discover.add_argument("--keywords", "--profile", dest="keyword_sets", action="append", default=[])
    discover.add_argument("--group", dest="keyword_groups", action="append", default=[])
    discover.add_argument("--limit", type=positive_limit, default=25)
    discover.add_argument("--strict", action="store_true")
    discover.add_argument("--no-filters", action="store_true", help="bypass keyword YAML filters: rules")

    listing = commands.add_parser("list", parents=[common], help="list tracked lot folders in the workspace")
    listing.add_argument("state", nargs="?", choices=STATE_CHOICES)
    listing.add_argument("--workspace", type=Path, default=None)

    move = commands.add_parser("move", parents=[common], help="move a tracked lot folder between states")
    move.add_argument("announcement")
    move.add_argument("lot")
    move.add_argument("state", choices=STATE_CHOICES)
    move.add_argument("--evidence", required=True)
    move.add_argument("--workspace", type=Path, default=None)
    move.add_argument("--no-specialists", action="store_true")
    move.add_argument("--no-material-resources", action="store_true")

    scan = commands.add_parser("scan-docs", parents=[common], help="scan lot docs for keyword set tech_doc_terms")
    scan.add_argument("path", type=Path)
    scan.add_argument("--keywords", dest="keyword_sets", action="append", default=[])
    scan.add_argument("--group", dest="keyword_groups", action="append", default=[])
    scan.add_argument("--workspace", type=Path, default=None)

    return parser


def main(argv=None):
    parser = build_parser()
    raw_argv = list(sys.argv[1:] if argv is None else argv)
    want_json = "--json" in raw_argv
    try:
        args = parser.parse_args(raw_argv)
        want_json = bool(getattr(args, "json_output", False)) or want_json
        if args.command == "search":
            print(search_url(args.query, au_status=ACTIVE_STATUS))
            return 0
        if args.command == "find":
            workspace = resolve_workspace(args.workspace, required=False)
            keywords = list(args.keywords)
            loaded_sets = []
            if args.keyword_sets or args.keyword_groups:
                resolved_kw, loaded_sets = resolve_workspace_keywords(
                    workspace,
                    platform="erg",
                    keyword_sets=args.keyword_sets or None,
                    keyword_groups=args.keyword_groups or None,
                )
                keywords = list(dict.fromkeys([*keywords, *resolved_kw]))
            find_lots(
                keywords,
                args.limit,
                workspace,
                args.new,
                au_status=ACTIVE_STATUS,
                strict=args.strict,
                per_keyword=args.per_keyword or args.stream,
                stream=args.stream,
                keyword_sets=loaded_sets,
                no_filters=args.no_filters,
            )
            return 0
        if args.command == "brief":
            brief_auction(args.identifier, au_status=ACTIVE_STATUS)
            return 0
        if args.command == "discover":
            workspace = resolve_workspace(args.workspace, required=True)
            loaded_sets = []
            if args.keyword:
                keywords = list(dict.fromkeys(args.keyword))
            elif args.keyword_sets or args.keyword_groups:
                keywords, loaded_sets = resolve_workspace_keywords(
                    workspace,
                    platform="erg",
                    keyword_sets=args.keyword_sets or None,
                    keyword_groups=args.keyword_groups or None,
                )
            else:
                keywords, loaded_sets = resolve_workspace_keywords(workspace, platform="erg")
            buf = io.StringIO()
            partial_err = None
            with redirect_stdout(buf):
                try:
                    find_lots(
                        keywords,
                        args.limit,
                        workspace,
                        new_only=True,
                        au_status=ACTIVE_STATUS,
                        strict=args.strict,
                        per_keyword=bool(args.keyword or args.keyword_sets or args.keyword_groups),
                        stream=False,
                        keyword_sets=loaded_sets,
                        no_filters=args.no_filters,
                    )
                except ZakupError as exc:
                    if exc.code == "PARTIAL_SEARCH_FAILURE":
                        partial_err = exc
                    else:
                        raise
            rows = json.loads(buf.getvalue() or "[]")
            save_candidates(workspace, rows)
            if partial_err is not None:
                raise partial_err
            return 0
        if args.command == "list":
            workspace = resolve_workspace(args.workspace, required=True)
            records = list_records(workspace, args.state)
            if args.json_output:
                print(json.dumps([str(p) for p in records], ensure_ascii=False))
            else:
                for path in records:
                    print(path)
            return 0
        if args.command == "move":
            workspace = resolve_workspace(args.workspace, required=True)
            dest = move_record(
                workspace,
                args.announcement,
                args.lot,
                args.state,
                evidence=args.evidence,
                no_specialists=args.no_specialists,
                no_material_resources=args.no_material_resources,
            )
            if args.json_output:
                print(json.dumps({"moved_to": str(dest)}, ensure_ascii=False))
            else:
                print(dest)
            return 0
        if args.command == "scan-docs":
            workspace = resolve_workspace(args.workspace, required=False)
            report = scan_docs(
                args.path,
                args.keyword_sets or None,
                keyword_groups=args.keyword_groups or None,
                workspace=workspace,
            )
            if args.json_output:
                print(json.dumps(report, ensure_ascii=False))
            else:
                print(format_scan_docs_report(report))
            return 0
        return 0
    except ZakupError as err:
        return handle_cli_error(err, as_json=want_json)
    except (URLError, TimeoutError) as err:
        return handle_cli_error(classify_network_error(err, platform="erg"), as_json=want_json)
    except ValueError as err:
        return handle_cli_error(PortalParseError(str(err), platform="erg"), as_json=want_json)
    except OSError as err:
        return handle_cli_error(WorkspaceConfigError(str(err), platform="erg"), as_json=want_json)


if __name__ == "__main__":
    raise SystemExit(main())
