"""Unit tests for zakup_public.py and zakup CLI helpers."""
from contextlib import redirect_stdout
from importlib.machinery import SourceFileLoader
from importlib.util import module_from_spec, spec_from_loader
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

SKILL_DIR = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = SKILL_DIR / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import zakup_public as zp  # noqa: E402


def load_zakup_cli():
    path = SCRIPTS_DIR / "zakup"
    loader = SourceFileLoader("zakup_cli", str(path))
    spec = spec_from_loader("zakup_cli", loader)
    module = module_from_spec(spec)
    loader.exec_module(module)
    return module


zakup_cli = load_zakup_cli()


def make_lot(
    lot_number="89635242-ЗЦП1 ",
    announcement_number="18104450-1 ",
    lot_id=991001,
    announcement_id=41860122,
    status_id=9,
):
    return {
        "id": lot_id,
        "announcement_id": announcement_id,
        "announcement_number": announcement_number,
        "lot_number": lot_number,
        "announcement_name_ru": "Услуги по разработке веб-сайта",
        "name_ru": "Разработка сайта",
        "name_kk": "Сайт әзірлеу",
        "customers": [{"name_ru": "ГКП на ПХВ Тест"}],
        "organization_name": "ГКП на ПХВ Тест",
        "delivery_addresses": [{"name_ru": "г. Алматы"}],
        "total_price": 1500000.0,
        "purchase_method_name": "Запрос ценовых предложений",
        "status": {"id": status_id, "is_active": True},
        "status_name": "Опубликован (прием ценовых предложений)",
        "offer_start_date": "2020-01-01T00:00:00+05:00",
        "offer_end_date": "2099-12-31T23:59:59+05:00",
        "results_publication_date": None,
    }


def make_zip_bytes(entries):
    buf = io.BytesIO()
    with ZipFile(buf, "w") as archive:
        for name, data in entries.items():
            archive.writestr(name, data)
    return buf.getvalue()


class TrailingWhitespaceTests(unittest.TestCase):
    def test_resolve_lot_strips_trailing_whitespace(self):
        lot = make_lot(lot_number="89635242-ЗЦП1 ", announcement_number="18104450-1 ")
        with patch.object(zp, "public_json", return_value={"results": [lot], "next": None}):
            resolved = zp.resolve_lot(" 89635242-ЗЦП1 ", announcement=" 18104450-1 ")
        self.assertEqual(resolved["id"], lot["id"])

    def test_lot_summary_strips_lot_and_announcement(self):
        lot = make_lot(lot_number="89635242-ЗЦП1 ", announcement_number=" 18104450-1 ")
        summary = zp.lot_summary(lot)
        self.assertEqual(summary["lot"], "89635242-ЗЦП1")
        self.assertEqual(summary["announcement"], "18104450-1")

    def test_find_lots_excludes_trailing_space_lot_and_announcement(self):
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp)
            (ws / "giveup").mkdir()
            (ws / "giveup" / "skip.md").write_text("Declined 89635242-ЗЦП1\n", encoding="utf-8")
            (ws / "lost").mkdir()
            (ws / "lost" / "18104451-1_lost").mkdir()
            lot_giveup = make_lot(lot_number="89635242-ЗЦП1 ", announcement_number="18104450-1 ", lot_id=1)
            lot_lost = make_lot(lot_number="89635243-ЗЦП1 ", announcement_number="18104451-1 ", lot_id=2)
            lot_open = make_lot(lot_number="89635244-ЗЦП1 ", announcement_number="18104452-1 ", lot_id=3)
            with patch.object(zp, "open_lots", return_value=[lot_giveup, lot_lost, lot_open]):
                out = io.StringIO()
                with redirect_stdout(out):
                    zp.find_lots(["сайт"], limit=5, workspace=ws, new_only=False, max_budget=None)
            results = json.loads(out.getvalue())
            self.assertEqual([item["lot"] for item in results], ["89635244-ЗЦП1"])
            self.assertEqual([item["announcement"] for item in results], ["18104452-1"])


class UnifiedDocumentsTests(unittest.TestCase):
    def test_group_name_classification_ru_and_kk(self):
        lot = make_lot(lot_id=501, announcement_id=41860122)
        groups = [
            {
                "group": {"id": 9991, "name": "Техническая спецификация"},
                "is_require_suppliers": False,
                "files": [
                    {"lot": {"id": 501}, "file": {"filename": "ts_ru.docx", "file_url": "https://v3bl.goszakup.gov.kz/files/download_file/1/10"}},
                    {"lot": {"id": 999}, "file": {"filename": "other_lot.docx", "file_url": "https://v3bl.goszakup.gov.kz/files/download_file/1/11"}},
                ],
            },
            {
                "group": {"id": 9992, "name_kk": "Техникалық ерекшелік"},
                "is_require_suppliers": False,
                "files": [
                    {"lot": None, "file": {"filename": "ts_kk.pdf", "file_url": "https://v3bl.goszakup.gov.kz/files/download_file/1/12"}},
                ],
            },
            {
                "group": {"id": 9993, "name": "Проект договора об электронных закупках"},
                "is_require_suppliers": False,
                "files": [
                    {"lot": None, "file": {"filename": "contract.docx", "file_url": "https://v3bl.goszakup.gov.kz/files/download_file/1/13"}},
                ],
            },
            {
                "group": {"id": 9994, "name_kk": "Шарт жобасы"},
                "is_require_suppliers": False,
                "files": [
                    {"lot": None, "file": {"filename": "contract_kk.docx", "file_url": "https://v3bl.goszakup.gov.kz/files/download_file/1/14"}},
                ],
            },
            {
                "group": {"id": 9995, "name": "Обеспечение заявки"},
                "is_require_suppliers": True,
                "files": [],
            },
        ]
        with patch.object(zakup_cli, "public_json", return_value=groups):
            docs, bid_sec = zakup_cli.unified_documents(lot)
        self.assertEqual([d["name"] for d in docs["spec"]], ["ts_ru.docx", "ts_kk.pdf"])
        self.assertEqual([d["name"] for d in docs["contract"]], ["contract.docx", "contract_kk.docx"])
        self.assertTrue(bid_sec)

    def test_group_id_fallback_for_1008_and_1015(self):
        lot = make_lot(lot_id=501, announcement_id=41860122)
        groups = [
            {
                "group": {"id": 1008, "name": ""},
                "is_require_suppliers": False,
                "files": [{"lot": None, "file": {"filename": "spec_1008.docx", "file_url": "https://v3bl.goszakup.gov.kz/files/download_file/1/20"}}],
            },
            {
                "group": {"id": 1015, "name": ""},
                "is_require_suppliers": False,
                "files": [{"lot": None, "file": {"filename": "spec_1015.docx", "file_url": "https://v3bl.goszakup.gov.kz/files/download_file/1/21"}}],
            },
            {
                "group": {"id": 1006, "name": ""},
                "is_require_suppliers": False,
                "files": [{"lot": None, "file": {"filename": "contract_1006.docx", "file_url": "https://v3bl.goszakup.gov.kz/files/download_file/1/22"}}],
            },
        ]
        with patch.object(zakup_cli, "public_json", return_value=groups):
            docs, bid_sec = zakup_cli.unified_documents(lot)
        self.assertEqual([d["name"] for d in docs["spec"]], ["spec_1008.docx", "spec_1015.docx"])
        self.assertEqual([d["name"] for d in docs["contract"]], ["contract_1006.docx"])
        self.assertIsNone(bid_sec)


class AttachmentHandlingTests(unittest.TestCase):
    def test_detect_extension_for_non_docx_formats(self):
        xlsx = make_zip_bytes({"xl/workbook.xml": "<workbook/>"})
        plain_zip = make_zip_bytes({"readme.txt": "hello"})
        png = b"\x89PNG\r\n\x1a\n" + b"\x00" * 16
        rtf = b"{\\rtf1\\ansi test}"
        self.assertEqual(zakup_cli.detect_extension(xlsx, "estimate.xlsx"), ".xlsx")
        self.assertEqual(zakup_cli.detect_extension(plain_zip, "bundle.zip"), ".zip")
        self.assertEqual(zakup_cli.detect_extension(png, "diagram.png"), ".png")
        self.assertEqual(zakup_cli.detect_extension(rtf, "notes.rtf"), ".rtf")

    def test_extract_text_rejects_non_docx_with_specific_value_error(self):
        xlsx = make_zip_bytes({"xl/workbook.xml": "<workbook/>"})
        png = b"\x89PNG\r\n\x1a\n" + b"\x00" * 16
        with self.assertRaises(ValueError) as ctx_xlsx:
            zakup_cli.extract_text(xlsx, "estimate.xlsx")
        self.assertIn(".xlsx", str(ctx_xlsx.exception))
        with self.assertRaises(ValueError) as ctx_png:
            zakup_cli.extract_text(png, "scan.png")
        self.assertIn(".png", str(ctx_png.exception))

    def test_brief_lot_save_dir_handles_non_docx_without_crashing(self):
        lot = make_lot()
        docx = make_zip_bytes({
            "word/document.xml": (
                '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
                "<w:body><w:p><w:r><w:t>Spec text</w:t></w:r></w:p></w:body></w:document>"
            )
        })
        xlsx = make_zip_bytes({"xl/workbook.xml": "<workbook/>"})
        docs = {
            "spec": [
                {"name": "spec.docx", "url": "https://v3bl.goszakup.gov.kz/files/download_file/1/1"},
                {"name": "prices.xlsx", "url": "https://v3bl.goszakup.gov.kz/files/download_file/1/2"},
            ],
            "contract": [],
        }
        payloads = {
            "https://v3bl.goszakup.gov.kz/files/download_file/1/1": docx,
            "https://v3bl.goszakup.gov.kz/files/download_file/1/2": xlsx,
        }
        with tempfile.TemporaryDirectory() as tmp:
            save_dir = Path(tmp) / "docs"
            out = io.StringIO()
            with patch.object(zakup_cli, "resolve_lot", return_value=lot), \
                 patch.object(zakup_cli, "tender_documents", return_value=(docs, False)), \
                 patch.object(zakup_cli, "document_bytes", side_effect=lambda d: payloads[d["url"]]), \
                 redirect_stdout(out):
                zakup_cli.brief_lot("89635242-ЗЦП1", "spec", save_dir=save_dir)
            result = json.loads(out.getvalue())
            saved_spec = result["saved"]["spec"]
            self.assertEqual(len(saved_spec), 2)
            self.assertTrue((save_dir / "spec.docx").is_file())
            self.assertEqual((save_dir / "spec.txt").read_text(encoding="utf-8"), "Spec text")
            self.assertTrue((save_dir / "spec_2.xlsx").is_file())
            self.assertIn("extract_error", saved_spec[1])
            self.assertIn(".xlsx", saved_spec[1]["extract_error"])


class WorkspaceAndLegacyPolicyTests(unittest.TestCase):
    def test_procurement_workspace_detects_marker_or_returns_none(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "review").mkdir()
            nested = root / "nested" / "sub"
            nested.mkdir(parents=True)
            with patch.object(Path, "cwd", return_value=nested):
                self.assertEqual(zp.procurement_workspace(), root)

        with tempfile.TemporaryDirectory() as tmp:
            empty = Path(tmp) / "empty"
            empty.mkdir()
            fake_home = Path(tmp) / "home"
            fake_home.mkdir()
            with patch.object(Path, "cwd", return_value=empty), \
                 patch.object(Path, "home", return_value=fake_home):
                self.assertIsNone(zp.procurement_workspace())

    def test_no_legacy_procurement_gov_kz_in_scripts(self):
        for script in SCRIPTS_DIR.iterdir():
            if script.is_file():
                content = script.read_text(encoding="utf-8", errors="ignore")
                self.assertNotIn("procurement.gov.kz", content, f"Legacy host found in {script.name}")

    def test_document_bytes_rejects_procurement_gov_kz(self):
        with self.assertRaises(ValueError) as ctx:
            zakup_cli.document_bytes({"name": "a.docx", "url": "https://procurement.gov.kz/files/download_file/1/2"})
        self.assertIn("procurement.gov.kz", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
