#!/opt/ancs4linux/venv/bin/python
"""Wait for an incoming 6-digit eGov confirmation code via ancs4linux D-Bus."""

import argparse
import re
import sys
from gi.repository import GLib
from ancs4linux.common.apis import ObserverAPI, ShowNotificationData
from ancs4linux.common.dbus import EventLoop

CODE_RE = re.compile(r"\b(\d{6})\b")
EGOV_HINT_RE = re.compile(r"(egov|1414|код|code|растау|подтвержд)", re.IGNORECASE)
EGOV_SOURCE_RE = re.compile(r"\begov\b|\b1414\b", re.IGNORECASE)


def main() -> int:
    parser = argparse.ArgumentParser(description="Wait for a 6-digit eGov code from iPhone ANCS.")
    parser.add_argument("--timeout", type=int, default=90, help="Seconds to wait before timing out.")
    parser.add_argument(
        "--egov-only",
        action="store_true",
        help="Require an eGov or 1414 identifier for automated login.",
    )
    parser.add_argument(
        "--any",
        dest="any_code",
        action="store_true",
        help="Match any 6-digit code from any app (not just eGov/1414/SMS hints).",
    )
    args = parser.parse_args()

    loop = EventLoop()
    result = {"code": None}

    def on_notification(raw_json: str) -> None:
        data = ShowNotificationData.parse(raw_json)
        combined = f"{data.app_name or ''} {data.title or ''} {data.body or ''}"
        match = CODE_RE.search(combined)
        if not match:
            return
        if args.egov_only and not EGOV_SOURCE_RE.search(combined):
            return
        if not args.any_code and not EGOV_HINT_RE.search(combined):
            return
        result["code"] = match.group(1)
        print(result["code"], flush=True)
        loop.quit()

    def on_timeout() -> bool:
        print("TIMEOUT: No 6-digit code received.", file=sys.stderr, flush=True)
        loop.quit()
        return False

    observer_api = ObserverAPI.connect("ancs4linux.Observer")
    observer_api.ShowNotification.connect(on_notification)
    print("LISTENING", file=sys.stderr, flush=True)
    GLib.timeout_add_seconds(args.timeout, on_timeout)
    loop.run()

    return 0 if result["code"] else 1


if __name__ == "__main__":
    sys.exit(main())
