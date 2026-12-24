"""Regression checks for partial results and retry scheduling in Samruk search."""
import contextlib
from datetime import datetime
import io
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch


SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

from platforms.samruk import cli as samruk_cli  # noqa: E402
from platforms.samruk import records  # noqa: E402
from platforms.samruk import search  # noqa: E402
from zakup_core.errors import BrowserUnavailableError  # noqa: E402


class SearchTests(unittest.TestCase):
    def test_partial_rows_survive_and_retries_follow_first_pass(self):
        calls = []
        sessions = []

        @contextlib.contextmanager
        def browser():
            sessions.append("open")
            try:
                yield object()
            finally:
                sessions.append("close")

        def lookup(session, **kwargs):
            word = kwargs["keywords"][0]
            timeout = kwargs["response_timeout"]
            calls.append((word, timeout, kwargs["skip_ids"], kwargs["limit"]))
            row = {"id": 1, "number": 1, "nameRu": "relay", "advertStatus": "PUBLISHED"}
            if word == "bad":
                return {
                    "rows": [row] if timeout == 25 else [],
                    "visited": [1],
                    "error": "simulated body timeout",
                }
            return {"rows": [dict(row, id=2, number=2)], "visited": [2], "error": None}

        output = io.StringIO()
        argv = ["--jobs", "1", "--stream", "--all-status", "--limit", "2", "bad", "good"]
        with patch.object(search, "browser_session", browser), \
             patch.object(search, "browser_search", lookup), \
             contextlib.redirect_stdout(output), \
             contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(search.main(argv), 2)

        self.assertEqual([call[:2] for call in calls],
                         [("bad", 25), ("good", 25), ("bad", 40), ("bad", 60)])
        self.assertEqual(calls[2][2:], ([1], 1))
        self.assertEqual({json.loads(line)["announcement"] for line in output.getvalue().splitlines()}, {"1", "2"})
        self.assertEqual(sessions.count("open"), sessions.count("close"))

    def test_samruk_cli_emits_structured_json_zakup_errors(self):
        @contextlib.contextmanager
        def browser():
            yield object()

        def partial_lookup(session, **kwargs):
            word = kwargs["keywords"][0]
            if word == "bad":
                return {"rows": [], "visited": [], "error": "simulated timeout"}
            return {"rows": [{"id": 2, "number": 2, "nameRu": "relay", "advertStatus": "PUBLISHED"}], "visited": [2], "error": None}

        err_buf = io.StringIO()
        with patch.object(search, "browser_session", browser), \
             patch.object(search, "browser_search", partial_lookup), \
             contextlib.redirect_stdout(io.StringIO()), \
             contextlib.redirect_stderr(err_buf):
            rc = samruk_cli.main(["find", "--json", "--jobs", "1", "--all-status", "bad", "good"])
        self.assertEqual(rc, 2)
        last_line = err_buf.getvalue().strip().splitlines()[-1]
        payload = json.loads(last_line)
        self.assertEqual(payload["code"], "PARTIAL_SEARCH_FAILURE")
        self.assertEqual(payload["platform"], "samruk")

        # BrowserUnavailableError propagates with exit code 42 and structured JSON
        @contextlib.contextmanager
        def missing_browser():
            raise BrowserUnavailableError("playwright-cli missing", platform="samruk")
            yield  # pragma: no cover

        err_buf2 = io.StringIO()
        with patch.object(search, "browser_session", missing_browser), \
             contextlib.redirect_stdout(io.StringIO()), \
             contextlib.redirect_stderr(err_buf2):
            rc2 = samruk_cli.main(["find", "--json", "--jobs", "1", "relay"])
        self.assertEqual(rc2, 42)
        last_line2 = err_buf2.getvalue().strip().splitlines()[-1]
        payload2 = json.loads(last_line2)
        self.assertEqual(payload2["code"], "BROWSER_UNAVAILABLE")
        self.assertEqual(payload2["exit_code"], 42)
        self.assertEqual(payload2["platform"], "samruk")

    def test_cpp_method_and_tender_priority_in_records(self):
        self.assertEqual(records.METHODS["CPP"], "Запрос ценовых предложений на понижение")
        row = {
            "id": 999,
            "advertId": 123456,
            "advertNumber": 123456,
            "number": "1",
            "nameRu": "Трансформатор тока",
            "advertStatus": "PUBLISHED",
            "lotStatus": "PUBLISHED",
            "acceptanceBeginDateTime": "2026-01-01T09:00:00+05:00",
            "acceptanceEndDateTime": "2026-12-31T18:00:00+05:00",
            "sumTruNoNds": 1500000,
            "tenderType": "CPP",
            "tenderPriority": "HOLDING_PRODUCER",
            "truHistory": {"code": "271141.300.000024"},
        }
        now = datetime.fromisoformat("2026-06-01T12:00:00+05:00")
        detail = records.lot_detail(row)
        self.assertEqual(detail["tender_priority"], "HOLDING_PRODUCER")

        cand = records.candidate(row, now)
        self.assertIsNotNone(cand)
        self.assertEqual(cand["method"], "Запрос ценовых предложений на понижение")
        self.assertEqual(cand["tender_priority"], "HOLDING_PRODUCER")

        radar = records.radar_candidate(row)
        self.assertEqual(radar["method"], "Запрос ценовых предложений на понижение")
        self.assertEqual(radar["tender_priority"], "HOLDING_PRODUCER")

    def test_bare_enstru_keyword_emits_stderr_warning(self):
        @contextlib.contextmanager
        def browser():
            yield object()

        def empty_lookup(session, **kwargs):
            return {"rows": [], "visited": [], "error": None}

        out_buf = io.StringIO()
        err_buf = io.StringIO()
        with patch.object(search, "browser_session", browser), \
             patch.object(search, "browser_search", empty_lookup), \
             contextlib.redirect_stdout(out_buf), \
             contextlib.redirect_stderr(err_buf):
            rc = samruk_cli.main(["find", "--jobs", "1", "271141.300.000024"])

        self.assertEqual(rc, 0)
        self.assertEqual(json.loads(out_buf.getvalue()), [])
        stderr = err_buf.getvalue()
        self.assertIn("271141.300.000024", stderr)
        self.assertIn("--match", stderr)


if __name__ == "__main__":
    unittest.main()
