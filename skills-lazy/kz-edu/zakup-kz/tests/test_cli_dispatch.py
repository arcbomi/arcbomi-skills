"""Subprocess integration tests for platform CLIs, zakup dispatcher, and tenders wrapper."""
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"


class CliDispatchTests(unittest.TestCase):
    def test_platform_first_and_standalone_search_urls(self):
        cases = [
            ([str(SCRIPTS_DIR / "zakup-goszakup"), "search", "сайт"], "https://zakup.gov.kz/home/lots?"),
            ([str(SCRIPTS_DIR / "zakup"), "goszakup", "search", "сайт"], "https://zakup.gov.kz/home/lots?"),
            ([str(SCRIPTS_DIR / "zakup"), "gov", "search", "сайт"], "https://zakup.gov.kz/home/lots?"),
            ([str(SCRIPTS_DIR / "zakup-samruk"), "search", "реле"], "https://zakup.sk.kz/#/ext?"),
            ([str(SCRIPTS_DIR / "zakup"), "samruk", "search", "реле"], "https://zakup.sk.kz/#/ext?"),
            ([str(SCRIPTS_DIR / "zakup"), "sk", "search", "реле"], "https://zakup.sk.kz/#/ext?"),
            ([str(SCRIPTS_DIR / "zakup-eurasiantech"), "search", "--tab", "archive", "реле"], "https://eurasiantech-tender.kz/Home/Arhiv?"),
            ([str(SCRIPTS_DIR / "zakup"), "et", "search", "--tab", "canceled", "реле"], "https://eurasiantech-tender.kz/Home/Canceled?"),
        ]
        for cmd, expected_prefix in cases:
            proc = subprocess.run(cmd, capture_output=True, text=True, check=True)
            self.assertTrue(proc.stdout.strip().startswith(expected_prefix), f"{cmd} -> {proc.stdout!r}")

    def test_zakup_keywords_and_scan_docs_commands(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "keywords").mkdir()
            (root / "keywords" / "web.yaml").write_text(
                "id: web\nname: Web Dev\nsearch_terms:\n  ru:\n    - сайт\ntech_doc_terms:\n  must_any:\n    - веб-сайт\n  boost:\n    - SSL\n  exclude:\n    - лицензия ФСБ\n",
                encoding="utf-8",
            )
            lot = root / "goszakup" / "1_selecting" / "18104450-1_web"
            (lot / "docs").mkdir(parents=True)
            (lot / "docs" / "spec.txt").write_text("Разработка веб-сайт с SSL сертификатом.\n", encoding="utf-8")

            p_list = subprocess.run(
                [str(SCRIPTS_DIR / "zakup"), "keywords", "list", "--workspace", str(root / "goszakup"), "--json"],
                capture_output=True, text=True, check=True,
            )
            listed = json.loads(p_list.stdout)
            self.assertEqual([item["id"] for item in listed], ["web"])

            p_val = subprocess.run(
                [str(SCRIPTS_DIR / "zakup"), "keywords", "validate", "--workspace", str(root / "goszakup"), "--json"],
                capture_output=True, text=True, check=True,
            )
            validated = json.loads(p_val.stdout)
            self.assertTrue(validated[0]["valid"])

            p_scan = subprocess.run(
                [str(SCRIPTS_DIR / "zakup"), "scan-docs", str(lot), "--keywords", "web", "--workspace", str(root / "goszakup"), "--json"],
                capture_output=True, text=True, check=True,
            )
            scan_out = json.loads(p_scan.stdout)
            self.assertEqual(scan_out["verdict"], "strong_match")
            self.assertFalse(scan_out["disqualified"])
            self.assertIn("key_fields", scan_out)

            # Test `zakup keywords learn --json`
            (lot / "lot.json").write_text(
                json.dumps({"title": "Портал дистанционного обучения LMS", "tru_code": "620230.000.000099"}),
                encoding="utf-8",
            )
            p_learn = subprocess.run(
                [str(SCRIPTS_DIR / "zakup"), "keywords", "learn", "--workspace", str(root), "--json"],
                capture_output=True, text=True, check=True,
            )
            learn_out = json.loads(p_learn.stdout)
            self.assertEqual(learn_out["stats"]["positive_lots"], 1)
            self.assertEqual(learn_out["suggested_tru_codes"][0]["tru_code"], "620230.000.000099")

    def test_benchmark_cli_requires_tru_or_query(self):
        proc = subprocess.run(
            [str(SCRIPTS_DIR / "zakup"), "goszakup", "benchmark", "--json"],
            capture_output=True, text=True,
        )
        self.assertEqual(proc.returncode, 2)
        payload = json.loads(proc.stderr)
        self.assertEqual(payload["code"], "CLI_USAGE_ERROR")

    def test_structured_json_error_exit_codes(self):
        proc = subprocess.run(
            [str(SCRIPTS_DIR / "zakup"), "keywords", "show", "missing-set", "--json"],
            capture_output=True, text=True,
        )
        self.assertEqual(proc.returncode, 11)
        payload = json.loads(proc.stderr)
        self.assertEqual(payload["code"], "KEYWORD_SET_NOT_FOUND")
        self.assertEqual(payload["exit_code"], 11)

    def test_tenders_import_list_move_with_numbered_layout(self):
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp) / "goszakup"
            ws.mkdir()
            candidates_file = Path(tmp) / "candidates.json"
            candidates_file.write_text(
                json.dumps([{"announcement": "18104450-1", "lot": "89635242-ЗЦП1", "title": "Site"}]),
                encoding="utf-8",
            )
            subprocess.run(
                [str(SCRIPTS_DIR / "tenders"), "import", "--workspace", str(ws), str(candidates_file)],
                capture_output=True, text=True, check=True,
            )
            p_list = subprocess.run(
                [str(SCRIPTS_DIR / "tenders"), "list", "selecting", "--workspace", str(ws), "--json"],
                capture_output=True, text=True, check=True,
            )
            self.assertEqual(json.loads(p_list.stdout), ["1_selecting/18104450-1_89635242-ЗЦП1"])

            p_move = subprocess.run(
                [
                    str(SCRIPTS_DIR / "tenders"), "move", "18104450-1", "89635242-ЗЦП1", "giveup",
                    "--workspace", str(ws), "--evidence", "Too small", "--json",
                ],
                capture_output=True, text=True, check=True,
            )
            self.assertEqual(json.loads(p_move.stdout)["moved_to"], "1_giveup/18104450-1_89635242-ЗЦП1")
            self.assertTrue((ws / "1_giveup" / "18104450-1_89635242-ЗЦП1" / "giveup.md").is_file())

    def test_tenders_subdirectory_auto_discovery_and_scan_docs_format(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ws = root / "goszakup"
            lot_dir = ws / "1_selecting" / "18104450-1_89635242-ЗЦП1"
            (lot_dir / "docs").mkdir(parents=True)
            (lot_dir / "docs" / "spec.txt").write_text(
                "Срок поставки: 15 календарных дней.\nГарантийный срок: 12 месяцев.\nТребуется СТ-KZ.\n",
                encoding="utf-8",
            )
            # Run `tenders list --json` from inside 1_selecting/<lot>/ without --workspace
            p_list = subprocess.run(
                [str(SCRIPTS_DIR / "tenders"), "list", "--json"],
                cwd=str(lot_dir),
                capture_output=True,
                text=True,
                check=True,
            )
            self.assertEqual(json.loads(p_list.stdout), ["1_selecting/18104450-1_89635242-ЗЦП1"])

            # Verify `tenders scan-docs` text output includes key_fields via format_scan_docs_report
            p_scan = subprocess.run(
                [str(SCRIPTS_DIR / "tenders"), "scan-docs", str(lot_dir)],
                cwd=str(lot_dir),
                capture_output=True,
                text=True,
                check=True,
            )
            self.assertIn("Delivery terms:", p_scan.stdout)
            self.assertIn("Warranty:", p_scan.stdout)
            self.assertIn("ST-KZ/local=True", p_scan.stdout)

    def test_argparse_cli_usage_errors_emit_structured_json(self):
        cases = [
            ([str(SCRIPTS_DIR / "zakup"), "keywords", "show", "--json"], None),
            ([str(SCRIPTS_DIR / "tenders"), "move", "--json"], None),
            ([str(SCRIPTS_DIR / "zakup-goszakup"), "find", "--limit", "abc", "--json"], "goszakup"),
            ([str(SCRIPTS_DIR / "zakup-samruk"), "inspect", "--json"], "samruk"),
            ([str(SCRIPTS_DIR / "zakup-eurasiantech"), "find", "--tab", "bogus", "--json"], "eurasiantech"),
        ]
        for cmd, expected_platform in cases:
            proc = subprocess.run(cmd, capture_output=True, text=True)
            self.assertEqual(proc.returncode, 2, f"{cmd} -> rc={proc.returncode}, stderr={proc.stderr!r}")
            payload = json.loads(proc.stderr)
            self.assertTrue(payload["error"])
            self.assertEqual(payload["code"], "CLI_USAGE_ERROR")
            self.assertEqual(payload["exit_code"], 2)
            if expected_platform is not None:
                self.assertEqual(payload.get("platform"), expected_platform)

    def test_zakup_keywords_groups_show_validate_and_scan_docs_group(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "keywords" / "groups").mkdir(parents=True)
            (root / "keywords" / "ktp.yaml").write_text(
                "id: ktp\nname: KTP\nsearch_terms:\n  ru:\n    - БКТП\n"
                "tech_doc_terms:\n  must_any:\n    - БКТП\n  boost:\n    - 10/0,4\n",
                encoding="utf-8",
            )
            (root / "keywords" / "groups" / "client-a.yaml").write_text(
                "id: client-a\nname: Client A\nbin: '123456789012'\nkeyword_sets:\n  - ktp\nplatforms:\n  - goszakup\n",
                encoding="utf-8",
            )

            # `zakup keywords groups --json`
            p_groups = subprocess.run(
                [str(SCRIPTS_DIR / "zakup"), "keywords", "groups", "--workspace", str(root), "--json"],
                capture_output=True, text=True, check=True,
            )
            groups = json.loads(p_groups.stdout)
            self.assertEqual([g["id"] for g in groups], ["client-a"])
            self.assertEqual(groups[0]["bin"], "123456789012")

            # `zakup keywords list` (text output includes Groups summary)
            p_list_txt = subprocess.run(
                [str(SCRIPTS_DIR / "zakup"), "keywords", "list", "--workspace", str(root)],
                capture_output=True, text=True, check=True,
            )
            self.assertIn("Groups:", p_list_txt.stdout)
            self.assertIn("client-a", p_list_txt.stdout)

            # `zakup keywords show client-a --json` (auto-detects group)
            p_show = subprocess.run(
                [str(SCRIPTS_DIR / "zakup"), "keywords", "show", "client-a", "--workspace", str(root), "--json"],
                capture_output=True, text=True, check=True,
            )
            shown = json.loads(p_show.stdout)
            self.assertEqual(shown["id"], "client-a")
            self.assertEqual(shown["keyword_sets"], ["ktp"])

            # `zakup keywords validate --json` validates both sets and groups
            p_val = subprocess.run(
                [str(SCRIPTS_DIR / "zakup"), "keywords", "validate", "--workspace", str(root), "--json"],
                capture_output=True, text=True, check=True,
            )
            validated = json.loads(p_val.stdout)
            self.assertEqual([(v["kind"], v["id"], v["valid"]) for v in validated], [
                ("set", "ktp", True),
                ("group", "client-a", True),
            ])

            # `zakup scan-docs --group client-a`
            lot = root / "goszakup" / "1_selecting" / "18100001-1_ktp"
            (lot / "docs").mkdir(parents=True)
            (lot / "docs" / "spec.txt").write_text("БКТП 10/0,4 кВ\n", encoding="utf-8")
            for cmd in (
                [str(SCRIPTS_DIR / "zakup"), "scan-docs", str(lot), "--group", "client-a", "--workspace", str(root), "--json"],
                [str(SCRIPTS_DIR / "zakup-goszakup"), "scan-docs", str(lot), "--group", "client-a", "--workspace", str(root), "--json"],
                [str(SCRIPTS_DIR / "zakup-samruk"), "scan-docs", str(lot), "--group", "client-a", "--workspace", str(root), "--json"],
                [str(SCRIPTS_DIR / "zakup-eurasiantech"), "scan-docs", str(lot), "--group", "client-a", "--workspace", str(root), "--json"],
                [str(SCRIPTS_DIR / "tenders"), "scan-docs", str(lot), "--group", "client-a", "--workspace", str(root / "goszakup"), "--json"],
            ):
                p_scan = subprocess.run(cmd, capture_output=True, text=True, check=True)
                out = json.loads(p_scan.stdout)
                self.assertEqual(out["verdict"], "strong_match")
                self.assertEqual(out["keyword_groups"], ["client-a"])

            # Broken group reference exits 10 (WORKSPACE_CONFIG_ERROR)
            (root / "keywords" / "groups" / "bad-ref.yaml").write_text(
                "id: bad-ref\nname: Bad Ref\nkeyword_sets:\n  - missing-set\n",
                encoding="utf-8",
            )
            p_bad = subprocess.run(
                [str(SCRIPTS_DIR / "zakup"), "keywords", "validate", "--workspace", str(root), "--json"],
                capture_output=True, text=True,
            )
            self.assertEqual(p_bad.returncode, 10)
            err_payload = json.loads(p_bad.stderr)
            self.assertEqual(err_payload["code"], "WORKSPACE_CONFIG_ERROR")


if __name__ == "__main__":
    unittest.main()
